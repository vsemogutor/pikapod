from functools import lru_cache
from typing import Optional
import sys
from pathlib import Path

# Add parent backend to path to access existing modules
parent_path = Path(__file__).parent.parent
if str(parent_path) not in sys.path:
    sys.path.insert(0, str(parent_path))

from services.storage_manager import StorageManager
from services.podcast_generator import PodcastGenerator
from services.callin_manager import CallInManager

# Singleton instances
_storage_manager: Optional[StorageManager] = None
_podcast_generator: Optional[PodcastGenerator] = None
_callin_manager: Optional[CallInManager] = None

@lru_cache()
def get_storage_manager() -> StorageManager:
    global _storage_manager
    if _storage_manager is None:
        _storage_manager = StorageManager()
    return _storage_manager

@lru_cache()
def get_podcast_generator() -> PodcastGenerator:
    global _podcast_generator
    if _podcast_generator is None:
        _podcast_generator = PodcastGenerator(storage_manager=get_storage_manager())
    return _podcast_generator

@lru_cache()
def get_callin_manager() -> CallInManager:
    global _callin_manager
    if _callin_manager is None:
        _callin_manager = CallInManager()
    return _callin_manager
