from typing import Optional, List, Dict, Any
from tenacity import retry, wait_exponential, stop_after_attempt
from anyio import to_thread
from loguru import logger

from .models import (
    ProviderType, GenerationRequest
)
from .provider_manager import ProviderManager
from .config_manager import ModelConfigManager
from .message_utils import (
    MessageConverter, TokenManager, ResponseCleaner
)
from backend.config import settings
import requests
import time
from langchain_core.messages import AIMessage, ToolMessage

class LLMProvider:
    def __init__(self) -> None:
        self.default_temperature = ModelConfigManager.DEFAULT_TEMPERATURE
        self.provider_manager = ProviderManager()
        self.token_manager = TokenManager()
        self.message_converter = MessageConverter()

    def _resolve_model_name(self, request: GenerationRequest) -> str:
        """Resolve model name from request parameters."""
        # If model_spec is provided and it's a valid model, use it directly
        if request.model_spec and ModelConfigManager.is_valid_model(request.model_spec):
            return request.model_spec
        
        # Use boolean flags to determine default model
        if hasattr(request, 'use_websearch_model') and getattr(request, 'use_websearch_model', False):
            return ModelConfigManager.get_default_model('websearch')
        elif hasattr(request, 'use_reasoning_model') and getattr(request, 'use_reasoning_model', False):
            return ModelConfigManager.get_default_model('reasoning')
        elif hasattr(request, 'use_creative_model') and getattr(request, 'use_creative_model', False):
            return ModelConfigManager.get_default_model('creative')
        elif hasattr(request, 'use_small_model') and getattr(request, 'use_small_model', False):
            return ModelConfigManager.get_default_model('small')
        
        return ModelConfigManager.get_default_model('default')

    def _prepare_generation(self, request: GenerationRequest) -> tuple:
        """Prepare all components needed for content generation."""
        # Build messages
        messages = self.message_converter.build_messages(request.prompt, request.system_prompt)
        
        # Resolve model name
        model_name = self._resolve_model_name(request)
        
        # Get provider instance with JSON mode support
        provider = self.provider_manager.get_provider_for_model(model_name, request.json_mode)
        if not provider:
            # Try fallback
            provider = self.provider_manager.get_fallback_provider()
            if not provider:
                raise ValueError("No available providers configured")
            # Update model_name to reflect what we're actually using
            model_name = "fallback"
        
        # Get model limits
        input_limit, output_limit = ModelConfigManager.get_model_limits(model_name)
        
        # Handle message truncation
        if request.allow_truncate_message:
            messages = self.token_manager.truncate_messages(messages, input_limit)
        
        # Configure provider
        temperature = request.temperature or self.default_temperature
        max_tokens = request.max_tokens or output_limit
        
        # Configure provider for generation
        if temperature is not None:
            provider.temperature = temperature
            
        if max_tokens is not None and hasattr(provider, 'max_tokens'):
            provider.max_tokens = max_tokens
        
        # Provider-specific JSON/tool compatibility adjustments
        provider_type = ModelConfigManager.get_provider_for_model(model_name)
        
        # Gemini does not support function calling when response_mime_type is application/json.
        # If tools are requested, recreate provider without JSON MIME to enable function calling.
        if provider_type == ProviderType.GOOGLE and request.json_mode and request.tools:
            try:
                provider = self.provider_manager.get_provider_for_model(model_name, json_mode=False)
            except Exception:
                pass

        # Apply JSON mode for providers that support it via model kwargs
        if request.json_mode and hasattr(provider, 'model_kwargs'):
            # JSON mode handled by provider-specific implementations
            pass
        
        # Handle tools if supported
        if request.tools and hasattr(provider, 'bind_tools'):
            provider = provider.bind_tools(request.tools)
        elif request.tools:
            logger.warning("Tools not supported by this provider")
        
        langchain_messages = self.message_converter.to_langchain_messages(messages)
        
        return provider, langchain_messages, model_name

    @retry(wait=wait_exponential(), stop=stop_after_attempt(2))
    def generate_content(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        *,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        use_small_model: bool = False,
        use_creative_model: bool = False,
        use_reasoning_model: bool = False,
        use_web_search: bool = False,
        json_mode: bool = False,
        allow_truncate_message: bool = False,
        tools: Optional[List[Dict]] = None
    ) -> str:
        """Generate content using the specified model and parameters.
        
        Args:
            model: Either exact model name ("gpt-4.1", "claude-sonnet-4") or uses boolean flags below
            use_small_model: Use small/efficient model (gpt-4.1-mini)
            use_creative_model: Use creative model (gpt-4o)  
            use_reasoning_model: Use reasoning model (o3)
            use_deepseek_reasoning: Use DeepSeek reasoning model (sonar-reasoning-pro-deepseek)
            use_web_search: Use web search model (sonar-pro)
        """
        request = GenerationRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            model_spec=model,
            max_tokens=max_tokens,
            temperature=temperature,
            json_mode=json_mode,
            allow_truncate_message=allow_truncate_message,
            tools=tools
        )
        
        # Add boolean flags to request for legacy compatibility
        request.use_small_model = use_small_model
        request.use_creative_model = use_creative_model 
        request.use_reasoning_model = use_reasoning_model
        request.use_websearch_model = use_web_search
        
        try:
            provider, langchain_messages, model_name = self._prepare_generation(request)
            # If tools are provided and model supports structured tool calling, run with tool loop
            if tools:
                try:
                    tool_map = {t.name: t for t in tools}
                except Exception:
                    tool_map = {}

                def _extract_tool_calls(msg: AIMessage) -> List[Dict[str, Any]]:
                    extracted: List[Dict[str, Any]] = []
                    # Prefer generic tool_calls if present (LangChain normalized)
                    tool_calls = getattr(msg, "tool_calls", None)
                    if tool_calls:
                        for call in tool_calls or []:
                            if isinstance(call, dict):
                                extracted.append({
                                    "name": call.get("name"),
                                    "args": call.get("args") or call.get("input") or {},
                                    "id": call.get("id"),
                                })
                            else:
                                extracted.append({
                                    "name": getattr(call, "name", None),
                                    "args": getattr(call, "args", None) or getattr(call, "input", {}) or {},
                                    "id": getattr(call, "id", None),
                                })
                    else:
                        # Handle Anthropic-style tool_use in content blocks
                        content = getattr(msg, "content", None)
                        def maybe_add(item: Any) -> None:
                            if isinstance(item, dict) and item.get("type") == "tool_use":
                                extracted.append({
                                    "name": item.get("name"),
                                    "args": item.get("input") or {},
                                    "id": item.get("id"),
                                })
                        if isinstance(content, list):
                            for part in content:
                                maybe_add(part)
                        else:
                            maybe_add(content)
                    return [c for c in extracted if c.get("name")]

                ai_msg = provider.invoke(langchain_messages)
                # Execute tool-use loop until the model stops requesting tools (max 5 rounds)
                for _ in range(5):
                    tool_calls_normalized = _extract_tool_calls(ai_msg)
                    if not tool_calls_normalized:
                        break

                    # Append the assistant's tool-call turn
                    langchain_messages.append(AIMessage(content=ai_msg.content, tool_calls=getattr(ai_msg, "tool_calls", None)))

                    # Produce tool results for this round
                    for call in tool_calls_normalized:
                        tool_name = call.get("name")
                        tool_args = call.get("args") or {}
                        tool_call_id = call.get("id") or tool_name
                        if tool_name and tool_name in tool_map:
                            tool = tool_map[tool_name]
                            tool_result = tool.invoke(tool_args)
                            langchain_messages.append(ToolMessage(content=str(tool_result), tool_call_id=tool_call_id))

                    # Invoke again after adding all tool results for this round
                    ai_msg = provider.invoke(langchain_messages)

                response = ai_msg
            else:
                response = provider.invoke(langchain_messages)
            return ResponseCleaner.cleanup_response(response.content, json_mode)
        except Exception as e:
            logger.error(f"Error generating content with model {model_name}: {str(e)}")
            raise

    @retry(wait=wait_exponential(multiplier=1, min=4, max=60), stop=stop_after_attempt(5))
    async def generate_content_async(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        *,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        use_small_model: bool = False,
        use_creative_model: bool = False,
        use_reasoning_model: bool = False,
        use_web_search: bool = False,
        json_mode: bool = False,
        allow_truncate_message: bool = False,
        tools: Optional[List[Dict]] = None
    ) -> str:
        """Asynchronously generate content using the specified model and parameters.
        
        Args:
            model: Either exact model name ("gpt-4.1", "claude-sonnet-4") or uses boolean flags below
            use_small_model: Use small/efficient model (gpt-4.1-mini)
            use_creative_model: Use creative model (gpt-4o)  
            use_reasoning_model: Use reasoning model (o3)
            use_web_search: Use web search model (sonar-pro)
        """
        request = GenerationRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            model_spec=model,
            max_tokens=max_tokens,
            temperature=temperature,
            json_mode=json_mode,
            allow_truncate_message=allow_truncate_message,
            tools=tools
        )
        
        # Add boolean flags to request for legacy compatibility
        request.use_small_model = use_small_model
        request.use_creative_model = use_creative_model
        request.use_reasoning_model = use_reasoning_model
        request.use_websearch_model = use_web_search
        
        try:
            provider, langchain_messages, model_name = self._prepare_generation(request)
            response = await provider.ainvoke(langchain_messages)
            return ResponseCleaner.cleanup_response(response.content)
        except Exception as e:
            logger.error(f"Error generating content async with model {model_name}: {str(e)}")
            raise

    def websearch(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        *,
        use_deep_research: bool = False,
        allow_truncate_message: bool = False,
        timeout: int = 8*60,
        recency_filter: str | None = None, # "day" | "week" | "month"
        search_context_size: str | None = "medium", # "low" | "medium" | "high"
        user_location: Optional[Dict[str, str]] = None,
        json_schema: Optional[Dict[str, Any]] = None,                      
    ) -> str:
        """
        Call Perplexity Sonar (Pro / Deep-Research) and return the answer.
        Can't use langchain for this because it doesn't support the Perplexity API fully
        """

        try:
            model = ModelConfigManager.get_default_model('deep_research') if use_deep_research else ModelConfigManager.get_default_model('websearch')

            if (use_deep_research):
                system_prompt = "Use Deep Research and cite sources." + (system_prompt or "")
            else:
                system_prompt = system_prompt or "You are a helpful AI assistant."

            messages = [
                {"role": "system",
                "content": system_prompt},
                {"role": "user", "content": prompt},
            ]

            if allow_truncate_message:
                input_limit, _ = ModelConfigManager.get_model_limits(model)
                messages = self.token_manager.truncate_messages(messages, input_limit)

            payload: Dict[str, Any] = {
                "model": model,
                "messages": messages,
                "temperature": 0.2,
                "stream": False,
            }

            if json_schema:
                clean_schema = ResponseCleaner.clean_json_schema_for_perplexity(json_schema)
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "schema": clean_schema
                    }
                }

            web_opts: Dict[str, Any] = {}
            if search_context_size: web_opts["search_context_size"] = search_context_size
            loc = user_location or ModelConfigManager.DEFAULT_LOCATION
            web_opts["user_location"] = {"type": "approximate", "approximate": loc}
            payload["web_search_options"] = web_opts

            if recency_filter:                  
                payload["search_recency_filter"] = recency_filter

            headers = {
                "authorization": f"Bearer {settings.PERPLEXITY_API_KEY}",
                "content-type": "application/json",
                "accept": "application/json",
            }

            for attempt in range(3):
                try:
                    resp = requests.post(ModelConfigManager.PERPLEXITY_URL, json=payload,
                                        headers=headers, timeout=timeout)
                    resp.raise_for_status()
                    content = resp.json()["choices"][0]["message"]["content"]

                    logger.info(f"Perplexity response: {content}")
                    
                    return ResponseCleaner.cleanup_websearch_response(content)
                except requests.RequestException as exc:
                    logger.warning(f"Perplexity attempt {attempt + 1} failed: {exc}")
                    if attempt == 2:
                        raise
                    time.sleep(2 ** attempt)
                    timeout = timeout * 1.2
        except Exception as e:
            logger.error(f"Error websearching: {str(e)}, model: {model}, json_schema: {json_schema}, recency_filter: {recency_filter}, search_context_size: {search_context_size}")
            raise

    def get_all_available_models(self) -> List[str]:
        return self.provider_manager.get_all_available_models()
    
    def get_all_available_models_with_providers(self) -> List[Dict[str, str]]:
        return self.provider_manager.get_all_available_models_with_providers()

    # Legacy compatibility methods
    @staticmethod
    async def _alog(message: str) -> None:
        await to_thread.run_sync(logger.debug, message)

    def set_tokenizer(self, tokenizer) -> None:
        """Set custom tokenizer (legacy compatibility)."""
        self.token_manager.tokenizer = tokenizer