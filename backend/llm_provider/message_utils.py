from typing import List, Dict, Any, Optional
import json
import re
import tiktoken
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from loguru import logger

class MessageConverter:
    """Handles conversion between different message formats."""
    
    @staticmethod
    def to_langchain_messages(messages: List[Dict[str, str]]) -> List:
        """Convert OpenAI-style messages to LangChain message format."""
        langchain_messages = []
        for msg in messages:
            if msg["role"] == "system":
                langchain_messages.append(SystemMessage(content=msg["content"]))
            elif msg["role"] == "user":
                langchain_messages.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                langchain_messages.append(AIMessage(content=msg["content"]))
        return langchain_messages
    
    @staticmethod
    def build_messages(prompt: str, system_prompt: Optional[str] = None) -> List[Dict[str, str]]:
        """Build message list from prompt and system prompt."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return messages

class TokenManager:
    """Handles token counting and message truncation."""
    
    def __init__(self):
        self.tokenizer = tiktoken.get_encoding("cl100k_base")
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in a text string."""
        return len(self.tokenizer.encode(text))
    
    def truncate_messages(self, messages: List[Dict[str, str]], max_tokens: int) -> List[Dict[str, str]]:
        """Truncate messages to fit within token limit."""
        total_tokens = 0
        truncated_messages = []

        # Process messages in reverse order to keep the most recent ones
        for message in reversed(messages):
            message_tokens = self.count_tokens(message["content"])
            if total_tokens + message_tokens > max_tokens:
                remaining_tokens = max_tokens - total_tokens
                if remaining_tokens > 0:
                    truncated_content = self.tokenizer.decode(
                        self.tokenizer.encode(message["content"])[:remaining_tokens]
                    )
                    truncated_messages.insert(0, {
                        "role": message["role"],
                        "content": truncated_content + "... (truncated)"
                    })
                break
            truncated_messages.insert(0, message)
            total_tokens += message_tokens

        return truncated_messages

class ResponseCleaner:
    @staticmethod
    def cleanup_response(content, json_mode: bool = False) -> str:
        """Clean up response content by removing common artifacts."""
        # Handle case where content might be a list (e.g., from some LangChain providers)
        if isinstance(content, list):
            if all(isinstance(item, str) for item in content):
                content = ' '.join(content)
            elif len(content) > 0:
                content = str(content[0])
            else:
                content = ""
        
        content = str(content)

        if json_mode:
            content = ResponseCleaner._extract_json(content)
        else:
            if content.startswith("```json"):
                content = content[7:]
            if content.endswith("```"):
                content = content[:-3]

        return content.strip()
    
    @staticmethod
    def cleanup_websearch_response(content: str) -> str:
        """Clean up websearch response by removing thinking tags."""
        # Remove thinking tags from responses
        content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
        content = re.sub(r'<think>.*', '', content, flags=re.DOTALL)
        return content.strip()

    @staticmethod
    def clean_json_schema_for_perplexity(schema: Dict[str, Any]) -> Dict[str, Any]:
        """
        Clean JSON schema to remove features unsupported by Perplexity API.
        Perplexity doesn't support:
        - Recursive schemas
        - additionalProperties: True (unconstrained objects)
        - Some complex nested structures
        """
        def clean_object(obj):
            if isinstance(obj, dict):
                cleaned = {}
                for key, value in obj.items():
                    # Remove unsupported features
                    if key == "additionalProperties" and value is True:
                        continue  # Skip unconstrained additionalProperties
                    elif key in ["title", "default"]:
                        continue  # Remove title and default as they're not needed for validation
                    else:
                        cleaned[key] = clean_object(value)
                return cleaned
            elif isinstance(obj, list):
                return [clean_object(item) for item in obj]
            else:
                return obj
        
        return clean_object(schema)
    
    @staticmethod
    def _extract_json(content: str) -> str:
        """
        Smart JSON extraction from message content.
        Handles various LLM output formats and common JSON issues.
        """
        
        if not content or not content.strip():
            return content
            
        # Step 1: Remove common markdown formatting
        content = content.strip()
        
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
            
        content = content.strip()
        
        # Step 2: Try to parse as-is first
        try:
            parsed = json.loads(content)
            return json.dumps(parsed, ensure_ascii=False)
        except json.JSONDecodeError:
            pass
            
        # Step 3: Extract JSON objects from mixed content
        json_candidates = []
        
        # Look for JSON object patterns
        json_object_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
        json_array_pattern = r'\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]'
        
        # Find potential JSON objects
        for pattern in [json_object_pattern, json_array_pattern]:
            matches = re.finditer(pattern, content, re.DOTALL)
            for match in matches:
                candidate = match.group().strip()
                if candidate:
                    json_candidates.append(candidate)
        
        # Step 4: Try to fix common JSON issues and validate candidates
        for candidate in json_candidates:
            # Try original candidate first
            try:
                parsed = json.loads(candidate)
                return json.dumps(parsed, ensure_ascii=False)
            except json.JSONDecodeError:
                pass
                
            # Apply common fixes
            fixed_candidate = ResponseCleaner._fix_common_json_issues(candidate)
            try:
                parsed = json.loads(fixed_candidate)
                return json.dumps(parsed, ensure_ascii=False)
            except json.JSONDecodeError:
                continue
        
        # Step 5: If no valid JSON found, look for the largest JSON-like structure
        # Find content between first { and last }
        first_brace = content.find('{')
        last_brace = content.rfind('}')
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            potential_json = content[first_brace:last_brace + 1]
            try:
                fixed = ResponseCleaner._fix_common_json_issues(potential_json)
                parsed = json.loads(fixed)
                return json.dumps(parsed, ensure_ascii=False)
            except json.JSONDecodeError:
                pass
        
        # Step 6: Look for array patterns
        first_bracket = content.find('[')
        last_bracket = content.rfind(']')
        if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
            potential_json = content[first_bracket:last_bracket + 1]
            try:
                fixed = ResponseCleaner._fix_common_json_issues(potential_json)
                parsed = json.loads(fixed)
                return json.dumps(parsed, ensure_ascii=False)
            except json.JSONDecodeError:
                pass
        
        # Step 7: Return content if no valid JSON found
        return content
    
    @staticmethod
    def _fix_common_json_issues(json_str: str) -> str:
        # Remove comments (// and /* */)
        json_str = re.sub(r'//.*?$', '', json_str, flags=re.MULTILINE)
        json_str = re.sub(r'/\*.*?\*/', '', json_str, flags=re.DOTALL)
        
        # Fix trailing commas
        json_str = re.sub(r',(\s*[}\]])', r'\1', json_str)
        
        # Fix unquoted keys (basic cases)
        json_str = re.sub(r'(\w+)(\s*:\s*)', r'"\1"\2', json_str)
        
        # Fix single quotes to double quotes
        json_str = re.sub(r"'([^']*)'", r'"\1"', json_str)
        
        return json_str.strip()
    