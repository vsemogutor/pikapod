from typing import Dict, Optional, List
from loguru import logger
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.chat_models import ChatPerplexity
from langchain_core.language_models import BaseChatModel

from .models import ProviderType
from .config_manager import ModelConfigManager

class ProviderManager:
    def __init__(self):
        self.available_providers = ModelConfigManager.get_available_providers()
        self.provider_instances = {}
    
    def get_provider_for_model(self, model_name: str, json_mode: bool = False) -> Optional[BaseChatModel]:
        """Get a provider instance for a specific model."""

        if not model_name:
            return None

        provider_type = ModelConfigManager.get_provider_for_model(model_name)
        if not provider_type:
            logger.warning(f"Unknown model: {model_name}")
            return None
            
        if provider_type not in self.available_providers:
            logger.warning(f"Provider {provider_type.value} not configured")
            return None
        
        # Use cached instance or create new one - include JSON mode in cache key
        cache_key = f"{provider_type.value}:{model_name}:json_{json_mode}"
        if cache_key not in self.provider_instances:
            self.provider_instances[cache_key] = self._create_provider_instance(
                provider_type, model_name, json_mode
            )
        
        return self.provider_instances[cache_key]
    
    def get_all_available_models(self) -> List[str]:
        """Get all models that have available providers configured."""
        available_models = []
        
        for model_name, provider_type in ModelConfigManager.MODEL_PROVIDERS.items():
            if provider_type in self.available_providers:
                available_models.append(model_name)
        
        return sorted(available_models)
    
    def get_all_available_models_with_providers(self) -> List[Dict[str, str]]:
        """Get all models with their provider information."""
        available_models = []
        
        for model_name, provider_type in ModelConfigManager.MODEL_PROVIDERS.items():
            if provider_type in self.available_providers:
                available_models.append({
                    'name': model_name,
                    'provider': provider_type.value
                })
        
        return available_models
    
    def _create_provider_instance(self, provider_type: ProviderType, model_name: str, json_mode: bool = False) -> BaseChatModel:
        """Create a new provider instance for the given model."""
        api_key = self.available_providers[provider_type]
        
        if provider_type == ProviderType.GOOGLE:
            # Google supports JSON mode via response_mime_type parameter
            if json_mode:
                return ChatGoogleGenerativeAI(
                    model=model_name,
                    google_api_key=api_key,
                    temperature=0.7,
                    response_mime_type="application/json"
                )
            else:
                return ChatGoogleGenerativeAI(
                    model=model_name,
                    google_api_key=api_key,
                    temperature=0.7
                )
        elif provider_type == ProviderType.PERPLEXITY:
            return ChatPerplexity(
                model=model_name,
                pplx_api_key=api_key,
                temperature=0.2
            )
        else:
            raise ValueError(f"Unsupported provider type: {provider_type}")
    
    def get_fallback_provider(self) -> Optional[BaseChatModel]:
        for provider_type in [ProviderType.GOOGLE, ProviderType.PERPLEXITY]:
            if provider_type in self.available_providers:
                default_model = ModelConfigManager.get_default_model('default')
                if ModelConfigManager.get_provider_for_model(default_model) == provider_type:
                    return self.get_provider_for_model(default_model)
        
        # If default not available, try any available provider
        if ProviderType.GOOGLE in self.available_providers:
            return self.get_provider_for_model('gemini-2.5-flash')
        elif ProviderType.PERPLEXITY in self.available_providers:
            return self.get_provider_for_model('sonar-pro')
        
        return None 

    def is_model_available(self, model_name: str) -> bool:
        return model_name in self.get_all_available_models()