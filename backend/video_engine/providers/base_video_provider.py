from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Set
import random

from ..avatar_manager import AvatarManager
from ...characters.character_manager import CharacterManager


class BaseVideoProvider(ABC):
    """Base class for video generation providers."""

    def __init__(self, name: str = "base"):
        self.avatar_manager = AvatarManager.get_instance()
        self.name = name

    def _preprocess_text(self, text: str) -> str:
        return text

    @abstractmethod
    def generate_video_for_segment(
        self,
        segment_dialogues: List[Dict],
        speaker_avatar_map: Dict[str, str],
        output_path: Path,
        number: int,
    ) -> List[Path]:
        """Generate video for a segment."""
        pass

    def is_avatar_available(self, avatar_id: str) -> bool:
        avatar = self.avatar_manager.get_avatar_by_name(avatar_id, provider=self.name)
        return avatar is not None

    def select_avatar(self, character_info: Dict, used: Set[str]) -> str:
        # First try to get avatar_name from character_info
        avatar_name = character_info.get("avatar_name")
        
        # If not found, try to match the character name with a character in the config
        if not avatar_name:
            char_manager = CharacterManager()
            char = char_manager.get_character_by_name(character_info.get("name"))
            if char:
                avatar_name = char.avatar_name
        
        # If we found an avatar_name, use it if available and not used
        if avatar_name and avatar_name not in used:
            avatar = self.avatar_manager.get_avatar_by_name(avatar_name, provider=self.name)
            if avatar:
                return avatar_name

        # Fall back to selecting from available avatars
        avatars = self.avatar_manager.get_avatars_by_criteria(provider=self.name)
        unused_avatars = [name for name in avatars.keys() if name not in used]
        
        if unused_avatars:
            return random.choice(unused_avatars)
        elif avatars:
            # If all avatars are used, just pick any avatar
            return random.choice(list(avatars.keys()))
        else:
            raise Exception(f"No {self.name} avatars available")