from abc import ABC, abstractmethod
from pydub import AudioSegment
from typing import Dict, Set
from ..voice_manager import VoiceManager

class TTSProvider(ABC):
    @abstractmethod
    def generate_audio(self, text: str, voice: str, instructions: str = None) -> AudioSegment:
        pass

    @abstractmethod
    def select_voice(self, speaker: Dict, used_voices: Set[str] = None) -> str:
        pass

    @abstractmethod
    def is_voice_available(self, voice: str) -> bool:
        pass

    def is_emotions_supported(self, model: str = None) -> bool:
        return False

    def apply_voice_transformation(self, audio_segment: AudioSegment, voice: str) -> AudioSegment:
        vm = VoiceManager()
        voice_config = vm.get_voice_by_name(voice)
        
        if voice_config and voice_config.volume_boost:
            audio_segment = audio_segment + voice_config.volume_boost
            
        return audio_segment 