import json
import os
from typing import Dict, List, Optional, Set, Union
from loguru import logger
from pathlib import Path
from .avatar import Avatar


class AvatarManager:
    # Class-level instance for singleton pattern
    _instance: Optional['AvatarManager'] = None
    
    def __init__(self, config_path: Optional[str] = None):
        if config_path:
            self.config_path = Path(config_path)
        else:
            # Default path relative to this file
            self.config_path = Path(__file__).parent.parent.parent / 'config' / 'avatars_config.json'
        
        self._avatars: Dict[str, Avatar] = self._load_avatar_configs()
        self._available_providers = self._determine_available_providers()
        
        AvatarManager._instance = self
    
    @classmethod
    def get_instance(cls, config_path: Optional[str] = None) -> 'AvatarManager':
        if cls._instance is None:
            cls._instance = cls(config_path)
        return cls._instance
        
    def _load_avatar_configs(self) -> Dict[str, Avatar]:
        try:
            with open(self.config_path, 'r') as f:
                raw_configs = json.load(f)
            
            avatars = {}
            avatar_configs = raw_configs.get('avatars', {})
            
            for avatar_name, config in avatar_configs.items():
                try:
                    avatars[avatar_name] = Avatar.from_dict(avatar_name, config)
                except Exception as e:
                    logger.error(f"Failed to load avatar '{avatar_name}': {e}")
                    continue
            
            logger.info(f"Loaded {len(avatars)} avatars from {self.config_path}")
            return avatars
        except FileNotFoundError:
            logger.warning(f"Avatar config file not found at {self.config_path}. Starting with empty config.")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in avatar config file: {e}")
            return {}
    
    def _save_avatar_configs(self) -> None:
        try:
            # Ensure directory exists
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Convert Avatar objects back to dictionaries for saving
            avatar_configs = {
                avatar_name: avatar.to_dict() 
                for avatar_name, avatar in self._avatars.items()
            }
            
            # Wrap in the expected JSON structure
            config_data = {
                'avatars': avatar_configs
            }
            
            with open(self.config_path, 'w') as f:
                json.dump(config_data, f, indent=2)
            logger.info(f"Avatar configurations saved to {self.config_path}")
        except Exception as e:
            logger.error(f"Failed to save avatar configurations: {e}")
            raise
    
    def _determine_available_providers(self) -> Set[str]:
        providers = set()
        for avatar in self._avatars.values():
            providers.add(avatar.provider)
        return providers
    
    def get_avatar_by_name(self, avatar_name: str, provider: Optional[str] = None) -> Optional[Avatar]:
        avatar = self._avatars.get(avatar_name)
        if avatar and provider and avatar.provider != provider:
            return None
        return avatar
    
    def get_all_avatars(self, provider: Optional[str] = None) -> Dict[str, Avatar]:
        filtered_avatars = {}
        for avatar_name, avatar in self._avatars.items():
            if provider and avatar.provider != provider:
                continue
            filtered_avatars[avatar_name] = avatar
        return filtered_avatars
    
    def get_avatars_by_provider(self, provider: str) -> Dict[str, Avatar]:
        return self.get_all_avatars(provider=provider)
    
    def get_avatars_by_criteria(self, 
                               provider: Optional[str] = None,
                               gender: Optional[str] = None,
                               type: Optional[str] = None,
                               tags: Optional[List[str]] = None) -> Dict[str, Avatar]:
        matching_avatars = {}
        
        for avatar_name, avatar in self._avatars.items():
            if avatar.matches_criteria(provider=provider, gender=gender, type=type, tags=tags):
                matching_avatars[avatar_name] = avatar
        
        return matching_avatars
    
    def get_all_providers(self) -> List[str]:
        return list(self._available_providers)
    
    def add_avatar(self, avatar_name: str, avatar_config: Union[Dict, Avatar]) -> bool:
        if avatar_name in self._avatars:
            logger.warning(f"Avatar '{avatar_name}' already exists")
            return False
        
        # Create Avatar object if a dict was passed
        if isinstance(avatar_config, dict):
            try:
                avatar = Avatar.from_dict(avatar_name, avatar_config)
            except Exception as e:
                logger.error(f"Invalid avatar configuration for '{avatar_name}': {e}")
                return False
        elif isinstance(avatar_config, Avatar):
            avatar = avatar_config
            avatar.name = avatar_name  # Ensure name matches
        else:
            raise ValueError("avatar_config must be a dictionary or Avatar object")
        
        self._avatars[avatar_name] = avatar
        self._available_providers.add(avatar.provider)
        
        # Save to file
        self._save_avatar_configs()
        
        logger.info(f"Added avatar '{avatar_name}' with provider '{avatar.provider}'")
        return True
    
    def remove_avatar(self, avatar_name: str) -> bool:
        if avatar_name not in self._avatars:
            logger.warning(f"Avatar '{avatar_name}' not found")
            return False
        
        removed_avatar = self._avatars.pop(avatar_name)
        
        # Update available providers
        self._available_providers = self._determine_available_providers()
        
        # Save to file
        self._save_avatar_configs()
        
        logger.info(f"Removed avatar '{avatar_name}' (provider: {removed_avatar.provider})")
        return True
    
    def update_avatar(self, avatar_name: str, avatar_config: Union[Dict, Avatar]) -> bool:
        if avatar_name not in self._avatars:
            logger.warning(f"Avatar '{avatar_name}' not found")
            return False
        
        # Create Avatar object if a dict was passed
        if isinstance(avatar_config, dict):
            try:
                avatar = Avatar.from_dict(avatar_name, avatar_config)
            except Exception as e:
                logger.error(f"Invalid avatar configuration for '{avatar_name}': {e}")
                return False
        elif isinstance(avatar_config, Avatar):
            avatar = avatar_config
            avatar.name = avatar_name  # Ensure name matches
        else:
            raise ValueError("avatar_config must be a dictionary or Avatar object")
        
        self._avatars[avatar_name] = avatar
        self._available_providers.add(avatar.provider)
        
        # Update available providers
        self._available_providers = self._determine_available_providers()
        
        # Save to file
        self._save_avatar_configs()
        
        logger.info(f"Updated avatar '{avatar_name}' with provider '{avatar.provider}'")
        return True
    
    def is_avatar_available(self, avatar_name: str) -> bool:
        avatar = self._avatars.get(avatar_name)
        return avatar is not None
    
    def reload_config(self) -> None:
        self._avatars = self._load_avatar_configs()
        self._available_providers = self._determine_available_providers()
        logger.info("Avatar configurations reloaded")