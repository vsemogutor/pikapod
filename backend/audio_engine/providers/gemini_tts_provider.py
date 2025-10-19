import io
from pathlib import Path
from loguru import logger
from pydub import AudioSegment
from typing import Dict, Set
import wave

from google import genai
from google.genai import types
from .base_tts_provider import TTSProvider
from ..voice_manager import VoiceManager


class GeminiTTSProvider(TTSProvider):    
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash-preview-tts"):
        self.api_key = api_key
        self.model = model
        self.client = genai.Client(api_key=api_key)
    
    def _wave_from_pcm(self, pcm_data: bytes, channels: int = 1, rate: int = 24000, sample_width: int = 2) -> AudioSegment:
        try:            
            # Create in-memory wave file
            wave_buffer = io.BytesIO()
            with wave.open(wave_buffer, 'wb') as wf:
                wf.setnchannels(channels)
                wf.setsampwidth(sample_width)
                wf.setframerate(rate)
                wf.writeframes(pcm_data)
            
            wave_buffer.seek(0)
            audio = AudioSegment.from_wav(wave_buffer)
            return audio
        except Exception as e:
            logger.error(f"Error converting PCM to AudioSegment: {e}")
            raise
    
    def _format_content_with_instructions(self, text: str, instructions: str = None) -> str:
        if not instructions:
            return text
        
        instructions = instructions.strip()
        
        if len(instructions.split()) > 3:
            return f"Speak {instructions}: {text}"
        
        # Default case - treat as style instruction
        return f"Say in a {instructions} style: {text}"

    def generate_audio(self, text: str, voice: str, instructions: str = None) -> AudioSegment:
        try:
            # Get the voice configuration to extract the provider-specific id
            vm = VoiceManager()
            voice_config = vm.get_voice_by_name(voice)
            
            if not voice_config:
                raise ValueError(f"Voice '{voice}' not found")
            
            if voice_config.provider != "gemini":
                raise ValueError(f"Voice '{voice}' is not a Gemini voice")
            
            gemini_voice_id = voice_config.get_provider_id("gemini")
            if not gemini_voice_id:
                # Fallback to voice name if no provider-specific ID is set
                gemini_voice_id = voice
                logger.warning(f"No Gemini provider ID found for voice '{voice}', using voice name as fallback")
            
            logger.debug(f"Using Gemini voice: {gemini_voice_id}")
            
            content_text = self._format_content_with_instructions(text, instructions)

            logger.info(f"Gemini TTS content: {content_text}")
            
            # Generate audio using Gemini TTS
            response = self.client.models.generate_content(
                model=self.model,
                contents=content_text,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                voice_name=gemini_voice_id
                            )
                        )
                    )
                )
            )

            logger.info(f"Gemini TTS response: {response}")
            
            # Extract audio data from response
            if not response.candidates or not response.candidates[0].content.parts:
                raise ValueError("No audio data received from Gemini TTS")
            
            audio_part = response.candidates[0].content.parts[0]
            if not hasattr(audio_part, 'inline_data') or not audio_part.inline_data:
                raise ValueError("No inline audio data found in response")
            
            audio_data = audio_part.inline_data.data
            
            # Log audio data info for debugging
            logger.info(f"Received {len(audio_data)} bytes of PCM data")
            
            # Check if we have meaningful audio data
            if len(audio_data) < 1000:  # Less than 1KB is likely not meaningful speech
                logger.warning(f"Received very small audio data ({len(audio_data)} bytes), this might be silent")
            
            # Convert PCM data to AudioSegment (Gemini returns PCM at 24kHz, 16-bit, mono)
            audio = self._wave_from_pcm(audio_data, channels=1, rate=24000, sample_width=2)
            
            # Check if the resulting audio has content
            if len(audio) == 0:
                raise ValueError("Generated audio has zero duration")
            elif len(audio) < 500:  # Less than 500ms might indicate a problem
                logger.warning(f"Generated very short audio ({len(audio)}ms), expected longer for text length {len(text)}")
            
            audio = self.apply_voice_transformation(audio, voice)
            
            logger.info(f"Successfully generated {len(audio)}ms of audio")
            
            return audio
            
        except Exception as e:
            logger.error(f"Error generating Gemini TTS audio: {str(e)}")
            raise

    def select_voice(self, speaker: Dict, used_voices: Set[str] = None) -> str:
        vm = VoiceManager()
        
        available_voices = vm.get_provider_voices("gemini")
        
        if not available_voices:
            raise ValueError("No Gemini voices available")
            
        if not used_voices:
            return available_voices[0]
            
        unused_voices = [voice for voice in available_voices if voice not in used_voices]
        if unused_voices:
            return unused_voices[0]
            
        return available_voices[0]

    def is_voice_available(self, voice: str) -> bool:
        vm = VoiceManager()
        voice_config = vm.get_voice_by_name(voice)
        return bool(voice_config and voice_config.provider == "gemini")

    def is_emotions_supported(self, model: str = None) -> bool:
        # Gemini TTS supports emotional control through natural language instructions
        return False 