from pathlib import Path
from loguru import logger
from pymediainfo import MediaInfo


class MediaUtils:
    @staticmethod
    def get_media_duration(media_path: Path) -> float:
        """Get media duration in seconds using pymediainfo for both video and audio files."""
        try:
            media_info = MediaInfo.parse(str(media_path))
            
            # Check for Video track first
            for track in media_info.tracks:
                if track.track_type == "Video":
                    duration_ms = track.duration
                    if duration_ms is not None:
                        return duration_ms / 1000.0  # Convert milliseconds to seconds
            
            # Check for Audio track if no video track found
            for track in media_info.tracks:
                if track.track_type == "Audio":
                    duration_ms = track.duration
                    if duration_ms is not None:
                        return duration_ms / 1000.0  # Convert milliseconds to seconds
            
            # Fallback to general track if no video or audio track found
            for track in media_info.tracks:
                if track.track_type == "General":
                    duration_ms = track.duration
                    if duration_ms is not None:
                        return duration_ms / 1000.0
                        
            logger.warning("Could not determine duration for media file: {}", media_path)
            return media_path.stat().st_size / (1024 * 1024)  # Approximate duration based on file size
        except Exception as e:
            logger.error("Error getting media duration for {}: {}", media_path, e)
            return 0.0
    
    @staticmethod
    def get_video_duration(video_path: Path) -> float:
        """Get video duration in seconds using pymediainfo. Alias for backward compatibility."""
        return MediaUtils.get_media_duration(video_path)