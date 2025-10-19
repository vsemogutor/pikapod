from .llm_provider import LLMProvider

# Export new components for advanced usage
from .models import (
    ProviderType,
    GenerationRequest
)
from .config_manager import ModelConfigManager
from .provider_manager import ProviderManager

# Singleton instance (backward compatibility)
llm_provider = LLMProvider()

# Export all for convenient importing
__all__ = [
    'LLMProvider',
    'llm_provider',
    'ProviderType',
    'GenerationRequest', 
    'ModelConfigManager',
    'ProviderManager',
] 