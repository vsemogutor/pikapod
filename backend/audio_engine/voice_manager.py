import json
import os
from typing import Dict, List, Optional, Set, Union
from loguru import logger
from pathlib import Path
from .voice import Voice
from ..utils.path_manager import PathManager


class VoiceManager:    
    def __init__(self, config_path: Optional[str] = None):
        if config_path:
            self.config_path = Path(config_path)
        else:
            self.config_path = PathManager.resolve_config_path("voices_config.json")
        
        self._voices: Dict[str, Voice] = self._load_voice_configs()
        self._available_providers = self._determine_available_providers()
        
    def _load_voice_configs(self) -> Dict[str, Voice]:
        try:
            with open(self.config_path, 'r') as f:
                raw_configs = json.load(f)
            
            voices = {}
            for voice_name, config in raw_configs.items():
                try:
                    voices[voice_name] = Voice.from_dict(voice_name, config)
                except Exception as e:
                    logger.error(f"Failed to load voice '{voice_name}': {e}")
                    continue
            
            return voices
        except FileNotFoundError:
            logger.warning(f"Voice config file not found at {self.config_path}. Starting with empty config.")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in voice config file: {e}")
            return {}
    
    def _save_voice_configs(self) -> None:
        try:
            # Ensure directory exists
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Convert Voice objects back to dictionaries for saving
            raw_configs = {
                voice_name: voice.to_dict() 
                for voice_name, voice in self._voices.items()
            }
            
            with open(self.config_path, 'w') as f:
                json.dump(raw_configs, f, indent=4)
            logger.info(f"Voice configurations saved to {self.config_path}")
        except Exception as e:
            logger.error(f"Failed to save voice configurations: {e}")
            raise
    
    def _determine_available_providers(self) -> Set[str]:
        providers = set()
        for voice in self._voices.values():
            providers.add(voice.provider)
        return providers
    
    def get_voice_by_name(self, voice_name: str) -> Optional[Voice]:
        return self._voices.get(voice_name)
    
    def get_all_voices(self) -> Dict[str, Voice]:
        return self._voices.copy()
    
    def get_voices_by_provider(self, provider: str) -> Dict[str, Voice]:
        return {
            voice_name: voice 
            for voice_name, voice in self._voices.items()
            if voice.provider == provider
        }
    
    def get_all_providers(self) -> List[str]:
        return list(self._available_providers)
    
    def add_voice(self, voice_name: str, voice_config: Union[Dict, Voice]) -> bool:
        if voice_name in self._voices:
            logger.warning(f"Voice '{voice_name}' already exists")
            return False
        
        # Create Voice object if a dict was passed
        if isinstance(voice_config, dict):
            try:
                voice = Voice.from_dict(voice_name, voice_config)
            except Exception as e:
                logger.error(f"Invalid voice configuration for '{voice_name}': {e}")
                return False
        elif isinstance(voice_config, Voice):
            voice = voice_config
            voice.name = voice_name  # Ensure name matches
        else:
            raise ValueError("voice_config must be a dictionary or Voice object")
        
        self._voices[voice_name] = voice
        self._available_providers.add(voice.provider)
        
        # Save to file
        self._save_voice_configs()
        
        logger.info(f"Added voice '{voice_name}' with provider '{voice.provider}'")
        return True
    
    def remove_voice(self, voice_name: str) -> bool:
        if voice_name not in self._voices:
            logger.warning(f"Voice '{voice_name}' not found")
            return False
        
        removed_voice = self._voices.pop(voice_name)
        
        # Update available providers
        self._available_providers = self._determine_available_providers()
        
        # Save to file
        self._save_voice_configs()
        
        logger.info(f"Removed voice '{voice_name}' (provider: {removed_voice.provider})")
        return True
    
    def update_voice(self, voice_name: str, voice_config: Union[Dict, Voice]) -> bool:
        if voice_name not in self._voices:
            logger.warning(f"Voice '{voice_name}' not found")
            return False
        
        # Create Voice object if a dict was passed
        if isinstance(voice_config, dict):
            try:
                voice = Voice.from_dict(voice_name, voice_config)
            except Exception as e:
                logger.error(f"Invalid voice configuration for '{voice_name}': {e}")
                return False
        elif isinstance(voice_config, Voice):
            voice = voice_config
            voice.name = voice_name  # Ensure name matches
        else:
            raise ValueError("voice_config must be a dictionary or Voice object")
        
        self._voices[voice_name] = voice
        self._available_providers.add(voice.provider)
        
        # Update available providers
        self._available_providers = self._determine_available_providers()
        
        # Save to file
        self._save_voice_configs()
        
        logger.info(f"Updated voice '{voice_name}' with provider '{voice.provider}'")
        return True
    
    def get_voices_by_criteria(self, 
                              provider: Optional[str] = None,
                              gender: Optional[str] = None,
                              traits: Optional[List[str]] = None,
                              energy: Optional[str] = None) -> Dict[str, Voice]:
        matching_voices = {}
        
        for voice_name, voice in self._voices.items():
            if voice.matches_criteria(provider=provider, gender=gender, traits=traits, energy=energy):
                matching_voices[voice_name] = voice
        
        return matching_voices
    
    def get_voice_provider_mapping(self, enabled_providers: Optional[Set[str]] = None) -> Dict[str, str]:
        if enabled_providers is None:
            enabled_providers = self._available_providers
        
        return {
            voice_name: voice.provider
            for voice_name, voice in self._voices.items()
            if voice.provider in enabled_providers
        }
    
    def is_voice_available(self, voice_name: str, enabled_providers: Optional[Set[str]] = None) -> bool:
        voice = self._voices.get(voice_name)
        if not voice:
            return False
        
        if enabled_providers is None:
            return True
        
        return voice.provider in enabled_providers
    
    def get_provider_voices(self, provider: str) -> List[str]:
        return [
            voice_name for voice_name, voice in self._voices.items()
            if voice.provider == provider
        ]
    
    def get_voice_stats(self) -> Dict:
        stats = {
            'total_voices': len(self._voices),
            'total_providers': len(self._available_providers),
            'providers': list(self._available_providers),
            'voices_by_provider': {}
        }
        
        for provider in self._available_providers:
            provider_voices = self.get_provider_voices(provider)
            stats['voices_by_provider'][provider] = {
                'count': len(provider_voices),
                'voices': provider_voices
            }
        
        return stats
    
    def reload_config(self) -> None:
        self._voices = self._load_voice_configs()
        self._available_providers = self._determine_available_providers()
        logger.info("Voice configurations reloaded")
    
    def get_voices_with_heygen_support(self) -> Dict[str, Voice]:
        return {
            voice_name: voice 
            for voice_name, voice in self._voices.items()
            if voice.has_provider_id("heygen")
        }
    
    def get_voice_by_heygen_id(self, heygen_voice_id: str) -> Optional[Voice]:
        for voice in self._voices.values():
            if voice.get_provider_id("heygen") == heygen_voice_id:
                return voice
        return None 