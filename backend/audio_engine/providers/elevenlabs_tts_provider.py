from random import uniform
from loguru import logger  # type: ignore
from elevenlabs import ElevenLabs  # type: ignore
from pydub import AudioSegment  # type: ignore
import io
from typing import Dict, Set, Optional
from pathlib import Path
import requests  # type: ignore
import json
from ...config import settings
from .base_tts_provider import TTSProvider
from ..voice_manager import VoiceManager
from .tts_utils import TTSUtils
import re

class ElevenLabsTTSProvider(TTSProvider):
    def __init__(self, api_key: str = None):
        self.client = ElevenLabs(api_key=api_key or settings.ELEVENLABS_API_KEY)

    def preprocess_text(self, text: str, model: str = None) -> str:
        if self.is_emotions_supported(model):
            logger.info(f"Emotions supported by the model")
            text = TTSUtils.emotions_unify_square_brackets(text)
        else:
            logger.info(f"Emotions not supported by the model")
            text = TTSUtils.emotions_replace_with_basic(text)
        
        return text

    def generate_audio(self, text: str, voice: str, instructions: str = None) -> AudioSegment:
        try:
            vm = VoiceManager()
            voice_config = vm.get_voice_by_name(voice)

            if not voice_config:
                raise ValueError(f"Voice '{voice}' not found")
            
            # Use the voice id for the ElevenLabs provider
            voice_id = voice_config.get_provider_id("elevenlabs")
            if not voice_id:
                raise ValueError(f"No ElevenLabs provider ID found for voice '{voice}'")
            
            model_id = voice_config.model
            text = self.preprocess_text(text, voice_config.model)

            output_format = "mp3_44100_128"
            
            # Get the audio iterator from ElevenLabs
            audio_iterator = self.client.text_to_speech.convert(
                text=text,
                voice_id=voice_id,
                model_id=model_id,
                output_format=output_format
            )
            
            # Convert iterator to bytes
            audio_bytes = b''.join(audio_iterator)
            
            # Create audio segment from bytes
            audio_segment = AudioSegment.from_mp3(io.BytesIO(audio_bytes))

            if len(text) > 30:
                audio_segment = audio_segment + AudioSegment.silent(duration=uniform(0.1, 0.8))
            
            # Apply any voice-specific transformations
            audio_segment = self.apply_voice_transformation(audio_segment, voice)
                
            return audio_segment
        except Exception as e:
            logger.error(f"Error generating TTS audio with ElevenLabs: {str(e)}")
            raise

    def is_emotions_supported(self, model: str = None) -> bool:
        # Extract version from model name (e.g., "eleven_v3" -> "3", "eleven_v3.4" -> "3.4")
        version_match = re.search(r'eleven_v(\d+(?:\.\d+)?)', model)
        if not version_match:
            return False
            
        version = float(version_match.group(1))
        return version >= 3.0

    def select_voice(self, speaker: Dict, used_voices: Set[str] = None) -> str:
        vm = VoiceManager()
        
        available_voices = vm.get_provider_voices("elevenlabs")
        
        if not available_voices:
            raise ValueError("No ElevenLabs voices available")
            
        if not used_voices:
            return available_voices[0]
            
        unused_voices = [voice for voice in available_voices if voice not in used_voices]
        if unused_voices:
            return unused_voices[0]
            
        return available_voices[0]

    def is_voice_available(self, voice: str) -> bool:
        vm = VoiceManager()
        voice_config = vm.get_voice_by_name(voice)
        return bool(voice_config and voice_config.provider == "elevenlabs") 