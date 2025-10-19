from typing import Dict, Optional, Tuple
from .models import ProviderType
from ..config import settings

class ModelConfigManager:
    MODEL_TOKEN_LIMITS = {
        'gemini-2.5-flash-lite': (1000000, 8192),
        'gemini-2.5-pro': (2000000, 8192),
        'gemini-2.5-flash': (1000000, 8192),
        'gemini-2.0-flash-exp': (1000000, 8192),
        
        'sonar-reasoning': (200000, 16384),
        'sonar-reasoning-pro': (200000, 16384),
        'sonar-deep-research': (128000, 16384),
        'sonar-pro': (200000, 16384),
        
        # Perplexity DeepSeek models
        'deepseek-r1-1776': (128000, 16384)
    }

    # Default models for each use case
    DEFAULT_MODELS = {
        'default': 'gemini-2.0-flash-exp',
        'small': 'gemini-2.5-flash-lite', 
        'creative': 'gemini-2.5-pro',
        'reasoning': 'deepseek-r1-1776',
        'websearch': 'sonar-pro',
        'deep_research': 'sonar-deep-research',
    }
    
    # Default temperature for LLM requests
    DEFAULT_TEMPERATURE: float = 0.7

    MODEL_PROVIDERS = {
        'gemini-2.5-flash-lite': ProviderType.GOOGLE,
        'gemini-2.5-pro': ProviderType.GOOGLE,
        'gemini-2.5-flash': ProviderType.GOOGLE,
        'gemini-2.0-flash-exp': ProviderType.GOOGLE,
        
        'sonar-reasoning': ProviderType.PERPLEXITY,
        'sonar-reasoning-pro': ProviderType.PERPLEXITY,
        'sonar-deep-research': ProviderType.PERPLEXITY,
        'sonar-pro': ProviderType.PERPLEXITY,
        
        # Perplexity DeepSeek models
        'deepseek-r1-1776': ProviderType.PERPLEXITY,
    }

    DEFAULT_LOCATION = {
        "country": "US", 
        "region": "California",
        "city": "San Francisco",
    }

    PERPLEXITY_URL = "https://api.perplexity.ai/chat/completions"

    @classmethod
    def get_model_limits(cls, model_name: str) -> Tuple[int, int]:
        return cls.MODEL_TOKEN_LIMITS.get(model_name, (128000, 4096))

    @classmethod
    def get_provider_for_model(cls, model_name: str) -> Optional[ProviderType]:
        return cls.MODEL_PROVIDERS.get(model_name)

    @classmethod
    def get_default_model(cls, model_type: Optional[str] = None) -> str:
        if not model_type:
            return cls.DEFAULT_MODELS.get('default')
        
        return cls.DEFAULT_MODELS.get(model_type, cls.DEFAULT_MODELS['default'])

    @classmethod
    def is_valid_model(cls, model_name: str) -> bool:
        return model_name in cls.MODEL_TOKEN_LIMITS

    @classmethod
    def get_available_providers(cls) -> Dict[ProviderType, str]:
        available = {}
        
        if hasattr(settings, 'GEMINI_API_KEY') and settings.GEMINI_API_KEY:
            available[ProviderType.GOOGLE] = settings.GEMINI_API_KEY
            
        if hasattr(settings, 'PERPLEXITY_API_KEY') and settings.PERPLEXITY_API_KEY:
            available[ProviderType.PERPLEXITY] = settings.PERPLEXITY_API_KEY
            
        return available 