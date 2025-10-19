import os
from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # API Keys
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")  # Used for podcast script generation
    ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")  # Used for TTS and conversational AI
    HEYGEN_API_KEY: str = os.getenv("HEYGEN_API_KEY", "")  # Used for video generation
    PERPLEXITY_API_KEY: str = os.getenv("PERPLEXITY_API_KEY", "")  # Optional: for web search
    
    # ElevenLabs settings
    ELEVENLABS_MODEL: str = "eleven_multilingual_v2"
    
    # Video settings
    USE_TTS_FOR_VIDEO: bool = False
    
    # TTS settings
    DEFAULT_TTS_PROVIDER: str = "elevenlabs"
    
    # Debug
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "allow"  # Allow extra fields from environment

settings = Settings()
