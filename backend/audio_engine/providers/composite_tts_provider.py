from loguru import logger
from pydub import AudioSegment
from typing import Dict, List, Optional, Set
from pathlib import Path
from ...config import settings
from .base_tts_provider import TTSProvider
from ..voice_manager import VoiceManager
from ...characters import CharacterManager
import random

class CompositeTTSProvider(TTSProvider):
    def __init__(self, providers: Dict[str, TTSProvider], rules: Optional[List[dict]] = None):
        """
        Initialize with a dictionary of providers and optional rules.
        The key is the provider name (e.g., 'openai', 'elevenlabs')
        Rules is a list of dicts: {"provider": ..., "if": {criteria}}
        """
        self.providers = providers
        self.rules = rules or []
        logger.info(f"Rules: {self.rules}")
        # Determine enabled providers from rules
        self.enabled_providers = set(rule["provider"] for rule in self.rules if "provider" in rule)
        logger.info(f"Enabled providers: {self.enabled_providers}")
        if not self.enabled_providers:
            self.enabled_providers = set(providers.keys())
        
        self.voice_manager = VoiceManager()
        self.voice_provider_mapping = self.voice_manager.get_voice_provider_mapping(self.enabled_providers)
        self.character_manager = CharacterManager()

    def get_provider_for_voice(self, voice: str) -> TTSProvider:
        voice_config = self.voice_manager.get_voice_by_name(voice)
        provider_name = voice_config.provider if voice_config else None
        
        # If voice not found or provider not enabled, use default
        if not provider_name or provider_name not in self.enabled_providers:
            logger.warning(f"Voice '{voice}' is not available for enabled providers {self.enabled_providers}. Using default provider.")
            provider = self.providers.get(settings.DEFAULT_TTS_PROVIDER)
            if not provider:
                raise ValueError(f"No TTS provider available for voice {voice}")
            return provider
            
        # Return the provider
        provider = self.providers.get(provider_name)
        if not provider:
            raise ValueError(f"Provider {provider_name} not found for voice {voice}")
        return provider

    def generate_audio(self, text: str, voice: str, instructions: str = None) -> AudioSegment:
        try:
            # Select the appropriate provider
            provider = self.get_provider_for_voice(voice)
            # Generate audio using the selected provider
            return provider.generate_audio(text, voice, instructions)
        except Exception as e:
            logger.error(f"Error generating TTS audio with composite provider: {str(e)}")
            raise

    def is_voice_available(self, voice: str) -> bool:
        voice_lower = voice.lower()
        all_voices = self.voice_manager.get_all_voices()
        voice_config = next((config for name, config in all_voices.items() if name.lower() == voice_lower), None)
        if not voice_config:
            return False
        provider_name = voice_config.provider
        return provider_name in self.enabled_providers

    def _get_rule_matching_voices(self, available_voices: List[str], speaker: Dict) -> Set[str]:
        """Get all voices that match any of the provider rules based on speaker data."""
        rule_matching_voices = set()
        
        # First, get all voices for each provider
        provider_voices = {}
        for voice, provider in self.voice_provider_mapping.items():
            if provider not in provider_voices:
                provider_voices[provider] = []
            provider_voices[provider].append(voice)
        
        # Then apply rules in sequence
        for rule in self.rules:
            provider_name = rule.get("provider")
            if provider_name not in self.providers or provider_name not in provider_voices:
                continue
                
            criteria = rule.get("if", {})
            if not criteria:  # If no criteria, all voices from this provider match
                rule_matching_voices.update(provider_voices[provider_name])
                continue
                
            # Check if speaker matches the rule criteria
                match = True
                for key, value in criteria.items():
                    # Support 'any' wildcard
                    if value == "any":
                        continue
                # Check if the speaker metadata matches the rule
                v = speaker.get(key)
                if isinstance(v, list):
                    if value not in v:
                        match = False
                        break
                    else:
                        if v != value:
                            match = False
                            break
                if match:
                    rule_matching_voices.update(provider_voices[provider_name])
                    
        # If no voices matched the rules, use all available voices
        if not rule_matching_voices:
            logger.warning("No voices matched the rules, using all available voices")
            return set(available_voices)
            
        return rule_matching_voices

    def select_voice(self, speaker: Dict, used_voices: Set[str] = None) -> str:
        # Extract speaker name safely
        speaker_name = speaker.get("name", f"unknown_{random.randint(1000, 9999)}")

        # Get all character voices that are already assigned
        character_voices = set()
        for character in self.character_manager.get_all_characters():
            if "voice_name" in character:
                character_voices.add(character["voice_name"])

        # Combine character voices with used_voices
        all_used_voices = set(used_voices or []) | character_voices

        # Extract voice characteristics from description
        voice_desc = speaker.get("voice_description", "")
        voice_traits = set()
        special_traits = set()  # For epic, robotic, advertisement traits

        def check_special_traits(text: str) -> None:
            """Helper function to check for special traits in text."""
            if not text:
                return
            text = str(text).lower()
            if "epic" in text:
                special_traits.add("epic")
            if "robotic" in text or "robot" in text:
                special_traits.add("robotic")
            if any(word in text for word in ["advertisement", "announcement", "announcer", "commercial"]):
                special_traits.add("advertisement")

        # Check all relevant fields for special traits
        check_special_traits(speaker.get("personality", ""))
        check_special_traits(speaker.get("description", ""))
        
        # Process voice description
        if isinstance(voice_desc, str):  # Handle legacy string format
            check_special_traits(voice_desc)
            desc = voice_desc.lower()
            # Regular traits
            traits = ["deep", "warm", "energetic", "clear", "professional", "friendly",
                    "authoritative", "calm", "expressive", "dynamic", "serious",
                    "commanding", "bright", "enthusiastic", "youthful"]
            voice_traits.update(trait for trait in traits if trait in desc)
        elif isinstance(voice_desc, dict):  # Handle structured format
            for field in ["affect", "tone", "emotion", "personality"]:
                if field in voice_desc:
                    check_special_traits(voice_desc[field])
                    desc = str(voice_desc[field]).lower()
                    # Regular traits
                    traits = ["deep", "warm", "energetic", "clear", "professional", "friendly",
                            "authoritative", "calm", "expressive", "dynamic", "serious",
                            "commanding", "bright", "enthusiastic", "youthful"]
                    voice_traits.update(trait for trait in traits if trait in desc)

        # Extract gender and personality
        gender = speaker.get("gender", "").lower()
        personality = speaker.get("personality", "").lower()

        if not gender:
            logger.warning(f"No gender specified for speaker {speaker_name}, defaulting to 'any'")
            gender = "any"

        # Add traits from personality description
        traits = ["deep", "warm", "energetic", "clear", "professional", "friendly",
                "authoritative", "calm", "expressive", "dynamic", "serious",
                "commanding", "bright", "enthusiastic", "youthful"]
        voice_traits.update(trait for trait in traits if trait in personality)

        # Determine energy level
        energy = "moderate"
        if any(trait in voice_traits for trait in ["energetic", "enthusiastic", "dynamic"]):
            energy = "high"
        elif any(trait in voice_traits for trait in ["calm", "serious"]):
            energy = "low"

        # First, get all available voices
        available_voices = list(self.voice_provider_mapping.keys())
        
        # Apply rules first to get provider-matching voices
        rule_matching_voices = self._get_rule_matching_voices(available_voices, speaker)
        
        all_voices = self.voice_manager.get_all_voices()
        gender_matching_voices = {
            voice: config for voice, config in all_voices.items()
            if voice in rule_matching_voices and (config.gender == gender or gender == "any")
        }

        if not gender_matching_voices:
            logger.warning(f"No voices available for gender '{gender}' after rule matching")
            gender_matching_voices = {
                voice: config for voice, config in all_voices.items()
                if voice in rule_matching_voices
            }

        # Special trait handling
        if special_traits:
            special_matching_voices = []
            for voice, config in gender_matching_voices.items():
                if all_used_voices and voice in all_used_voices:
                    continue
                voice_traits_set = set(config.traits)
                # Check if voice has any of the required special traits
                if any(trait in voice_traits_set for trait in special_traits):
                    special_matching_voices.append(voice)
            
            if special_matching_voices:
                logger.info(f"Found voices matching special traits {special_traits}")
                return random.choice(special_matching_voices)
            else:
                logger.warning(f"No voices found matching special traits {special_traits}, falling back to regular matching")

        # Find matching voices by traits and energy
        matching_voices = []
        for voice in gender_matching_voices:
            if all_used_voices and voice in all_used_voices:
                continue
            config = all_voices.get(voice)
            if not config:
                continue
            # Skip voices with special traits unless specifically requested
            voice_traits_set = set(config.traits)
            if any(trait in voice_traits_set for trait in ["epic", "robotic", "advertisement"]) and not special_traits:
                continue
            trait_matches = sum(1 for trait in voice_traits if trait in config.traits)
            if trait_matches < 1:
                continue
            if energy != config.energy:
                continue
            matching_voices.append(voice)

        # Fallbacks
        if not matching_voices:
            matching_voices = [
                voice for voice in gender_matching_voices
                if not all_used_voices or voice not in all_used_voices
            ]

        if not matching_voices:
            logger.warning(f"All voices for gender '{gender}' are in use. Reusing existing voices.")
            matching_voices = list(gender_matching_voices)

        if not matching_voices:
            logger.warning("No matching voices found at all. Choosing from all available voices.")
            selected_voice = random.choice(list(rule_matching_voices))
        else:
            selected_voice = random.choice(matching_voices)

        logger.info(f"Selected voice '{selected_voice}' for speaker {speaker_name}")
        return selected_voice 