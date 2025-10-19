from pydantic_settings import BaseSettings
from typing import List
import os
from pathlib import Path

class Settings(BaseSettings):
    # API Settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True
    
    # CORS
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # File Storage
    OUTPUT_DIR: str = os.getenv("OUTPUT_DIR", "../output")
    TEMP_DIR: str = os.getenv("TEMP_DIR", "../output/temp")
    
    # Podcast Settings
    DEFAULT_PODCAST_LENGTH: int = 3  # minutes
    MAX_PODCAST_LENGTH: int = 10  # minutes
    MAX_SEGMENT_LENGTH: float = 5.0  # minutes (HeyGen limit)
    
    # External APIs (will be loaded from parent backend/config)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")
    HEYGEN_API_KEY: str = os.getenv("HEYGEN_API_KEY", "")
    
    # Import existing settings from parent module
    @property
    def parent_settings(self):
        try:
            import sys
            # Add parent backend to path to access existing config
            parent_path = Path(__file__).parent.parent
            if str(parent_path) not in sys.path:
                sys.path.insert(0, str(parent_path))
            from config import settings as parent_settings
            return parent_settings
        except ImportError:
            return None
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Inherit API keys from parent settings if available
        if self.parent_settings:
            self.GEMINI_API_KEY = self.parent_settings.GEMINI_API_KEY or self.GEMINI_API_KEY
            self.ELEVENLABS_API_KEY = self.parent_settings.ELEVENLABS_API_KEY or self.ELEVENLABS_API_KEY
            self.HEYGEN_API_KEY = self.parent_settings.HEYGEN_API_KEY or self.HEYGEN_API_KEY
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "allow"

settings = Settings()
