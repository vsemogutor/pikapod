import json
from pathlib import Path
from loguru import logger
from backend.config import settings
from pydub import AudioSegment
from pydub.effects import normalize
from .providers import TTSProvider, CompositeTTSProvider, ElevenLabsTTSProvider, GeminiTTSProvider
import io
import random
import re
from typing import Dict, List
import tempfile
import os
from datetime import datetime
from backend.characters import CharacterManager
from backend.utils.path_manager import PathManager

class TTSEngine:
    def __init__(self, provider: TTSProvider = None, tts_rules: List[dict] = None):
        if provider:
            self.provider = provider
        else:
            # Use provided rules or default to ElevenLabs
            tts_rules = tts_rules or []
            providers = {
                "elevenlabs": ElevenLabsTTSProvider(),
                "gemini": GeminiTTSProvider(api_key=settings.GEMINI_API_KEY)
            }
            self.provider = CompositeTTSProvider(providers, rules=tts_rules)
        self.speaker_voices = {}  # Store voice assignments for speakers
        self.character_manager = CharacterManager()
        
    def generate_audio(self, transcript: dict) -> list[Path]:
        logger.info("Generating audio from transcript")
        # Reset speaker-voice mapping for new transcript
        self.speaker_voices = {}
        logger.info("Reset speaker-voice mapping for new transcript")
        
        audio_files = []
        for segment in transcript["segments"]:
            # Generate audio for the segment and get the output path
            output_path = self._generate_segment_audio(segment, transcript["speakers"])
            if output_path:
                audio_files.append(output_path)
        logger.info("Audio generation completed successfully")
        return audio_files

    def _select_voice(self, speaker: dict) -> str:
        # Extract speaker name safely
        speaker_name = speaker.get("name", f"unknown_{random.randint(1000, 9999)}")

        # Check if we already have a voice assigned for this speaker
        if speaker_name in self.speaker_voices:
            logger.info(f"Using existing voice '{self.speaker_voices[speaker_name]}' for speaker {speaker_name}")
            return self.speaker_voices[speaker_name]

        # Check if this is a predefined character with a voice_name
        if "speaker_id" in speaker or self.character_manager.get_character_by_name(speaker_name):

            character = self.character_manager.get_character_by_name(speaker_name)
            if character and hasattr(character, 'voice_name') and character.voice_name:
                voice_name = character.voice_name
                # Check if voice is available with the provider
                if self.provider.is_voice_available(voice_name):
                    logger.info(f"Using predefined voice '{voice_name}' for character {speaker_name}")
                    self.speaker_voices[speaker_name] = voice_name
                    return voice_name
                else:
                    raise ValueError(f"Voice '{voice_name}' is not available with provider {self.provider.__class__.__name__} for character {speaker_name}")

        # Get used voices
        used_voices = set(self.speaker_voices.values())

        # Use provider to select voice
        selected_voice = self.provider.select_voice(speaker, used_voices)
        self.speaker_voices[speaker_name] = selected_voice
        return selected_voice

    def _sanitize_path(self, path: str) -> str:
        # Replace invalid characters with underscores
        invalid_chars = r'[<>:"/\\|?*]'
        sanitized = re.sub(invalid_chars, '_', path)
        # Remove any consecutive underscores
        sanitized = re.sub(r'_+', '_', sanitized)
        # Remove leading/trailing underscores
        sanitized = sanitized.strip('_')
        return sanitized

    def _generate_segment_audio(self, segment: Dict, speakers: List[Dict]) -> Path:
        try:
            # Create segment directory
            segment_name = self._sanitize_path(segment['title'])
            segment_dir = PathManager.resolve_output_path("audio") / segment_name
            segment_dir.mkdir(parents=True, exist_ok=True)

            # Pre-build timeline elements
            elements = []  # list of (start_time_in_ms, audio_segment)
            timeline_end = 0  # longest point on timeline

            # Start tracking time
            current_time = 0

            # Process dialogues
            for i, dialogue in enumerate(segment['dialogues']):
                dialogue_audio = self._process_dialogue(dialogue, speakers)
                if not dialogue_audio:
                    continue

                delay = int(dialogue.get("delay", 0) * 1000)  # delay in ms

                start_time = current_time + delay  # when this dialogue should start
                if start_time < 0:
                    start_time = 0  # can't start before 0


                elements.append((start_time, dialogue_audio))

                # Update where we are in time
                dialogue_end = start_time + len(dialogue_audio)
                current_time = max(current_time, dialogue_end)
                timeline_end = max(timeline_end, dialogue_end)




            # Final assembly
            final_audio = AudioSegment.silent(duration=timeline_end + 1000)  # small extra padding

            for start_time, audio_piece in elements:
                final_audio = final_audio.overlay(audio_piece, position=start_time)

            if len(final_audio) == 0:
                raise ValueError("No audio was generated")

            # Save output
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            safe_filename = f"{self._sanitize_path(segment['title'])}_{timestamp}.mp3"
            output_path = segment_dir / safe_filename

            final_audio.export(str(output_path), format="mp3")
            logger.info(f"Generated audio for segment: {segment['title']}")

            return output_path

        except Exception as e:
            logger.error(f"Error generating segment audio: {e}")
            raise

    def _process_dialogue(self, dialogue: Dict, speakers: List[Dict]) -> AudioSegment:
        if not dialogue.get("text") or not dialogue["text"].strip():
            logger.warning("Skipping empty dialogue")
            return None
            
        # Get the appropriate voice
        speaker_name = dialogue.get("speaker", "unknown")
        speaker_name = re.sub(r'\([^)]*\)', '', speaker_name).strip()

        
        # Try exact match first
        speaker = next((s for s in speakers if s.get("name", "").lower() == speaker_name.lower()), None)
        
        # If no exact match, try matching by last name
        if not speaker:
            speaker = next((s for s in speakers if s.get("name", "").lower().split()[-1] == speaker_name.lower()), None)
        
        if not speaker:
            raise ValueError(f"Speaker {speaker_name} not found in speakers list for dialogue: {dialogue}")
            
        voice = self._select_voice(speaker)
            
        # Add dialogue-specific emotion and interaction
        emotion_instructions = dialogue.get("voice_description", "")

        # Combine all instructions
        final_instructions = f"{emotion_instructions}"
        
        # Generate TTS audio using the provider
        tts_audio = self.provider.generate_audio(
            dialogue["text"],
            voice,
            instructions=final_instructions
        )
            
                
        return tts_audio

    def generate_voice(self, text: str, voice_name: str) -> AudioSegment:
        return self.provider.generate_audio(text, voice_name)