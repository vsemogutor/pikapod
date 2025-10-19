import json
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
from loguru import logger

from backend.core.config import settings
from backend.models.podcast import PodcastMetadata, PodcastStatus, PodcastSegment

class StorageManager:
    """Manages file-based storage for podcasts"""
    
    def __init__(self, base_dir: Optional[str] = None):
        self.base_dir = Path(base_dir or settings.OUTPUT_DIR)
        self.podcasts_dir = self.base_dir / "podcasts"
        self.temp_dir = Path(settings.TEMP_DIR)
        
    def initialize(self):
        """Create necessary directories"""
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.podcasts_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Storage initialized at {self.base_dir}")
        
    def generate_podcast_id(self) -> str:
        """Generate a unique podcast ID"""
        return datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + str(uuid.uuid4())[:8]
        
    def get_podcast_dir(self, podcast_id: str) -> Path:
        """Get directory path for a specific podcast"""
        return self.podcasts_dir / podcast_id
        
    def create_podcast_structure(self, podcast_id: str) -> Dict[str, Path]:
        """Create directory structure for a new podcast"""
        podcast_dir = self.get_podcast_dir(podcast_id)
        
        dirs = {
            "root": podcast_dir,
            "videos": podcast_dir / "videos",
            "audio": podcast_dir / "audio",
            "temp": podcast_dir / "temp"
        }
        
        for dir_path in dirs.values():
            dir_path.mkdir(parents=True, exist_ok=True)
            
        return dirs
        
    def save_metadata(self, podcast_id: str, metadata: PodcastMetadata):
        """Save podcast metadata to JSON file"""
        podcast_dir = self.get_podcast_dir(podcast_id)
        metadata_path = podcast_dir / "metadata.json"
        
        # Convert to dict and handle datetime serialization
        metadata_dict = metadata.model_dump()
        metadata_dict["created_at"] = metadata.created_at.isoformat()
        metadata_dict["updated_at"] = metadata.updated_at.isoformat()
        
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata_dict, f, indent=2, ensure_ascii=False)
            
        logger.info(f"Saved metadata for podcast {podcast_id}")
        
    def load_metadata(self, podcast_id: str) -> Optional[PodcastMetadata]:
        """Load podcast metadata from JSON file"""
        metadata_path = self.get_podcast_dir(podcast_id) / "metadata.json"
        
        if not metadata_path.exists():
            return None
            
        try:
            with open(metadata_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            # Convert ISO strings back to datetime
            data["created_at"] = datetime.fromisoformat(data["created_at"])
            data["updated_at"] = datetime.fromisoformat(data["updated_at"])
            
            return PodcastMetadata(**data)
        except Exception as e:
            logger.error(f"Failed to load metadata for {podcast_id}: {e}")
            return None
            
    def save_transcript(self, podcast_id: str, transcript: Dict[str, Any]):
        """Save podcast transcript/script to JSON file"""
        podcast_dir = self.get_podcast_dir(podcast_id)
        transcript_path = podcast_dir / "transcript.json"
        
        with open(transcript_path, "w", encoding="utf-8") as f:
            json.dump(transcript, f, indent=2, ensure_ascii=False)
            
        logger.info(f"Saved transcript for podcast {podcast_id}")
        
    def load_transcript(self, podcast_id: str) -> Optional[Dict[str, Any]]:
        """Load podcast transcript from JSON file"""
        transcript_path = self.get_podcast_dir(podcast_id) / "transcript.json"
        
        if not transcript_path.exists():
            return None
            
        try:
            with open(transcript_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load transcript for {podcast_id}: {e}")
            return None
            
    def save_playlist(self, podcast_id: str, playlist: Dict[str, Any]):
        """Save video playlist information"""
        playlist_path = self.get_podcast_dir(podcast_id) / "videos" / "playlist.json"
        
        with open(playlist_path, "w", encoding="utf-8") as f:
            json.dump(playlist, f, indent=2)
            
        logger.info(f"Saved playlist for podcast {podcast_id}")
        
    def load_playlist(self, podcast_id: str) -> Optional[Dict[str, Any]]:
        """Load video playlist information"""
        playlist_path = self.get_podcast_dir(podcast_id) / "videos" / "playlist.json"
        
        if not playlist_path.exists():
            return None
            
        try:
            with open(playlist_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load playlist for {podcast_id}: {e}")
            return None
            
    def list_podcasts(self, page: int = 1, page_size: int = 20) -> List[PodcastMetadata]:
        """List all podcasts with pagination"""
        podcast_dirs = sorted(
            [d for d in self.podcasts_dir.iterdir() if d.is_dir()],
            key=lambda x: x.name,
            reverse=True
        )
        
        # Pagination
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        page_dirs = podcast_dirs[start_idx:end_idx]
        
        podcasts = []
        for podcast_dir in page_dirs:
            metadata = self.load_metadata(podcast_dir.name)
            if metadata:
                podcasts.append(metadata)
                
        return podcasts
        
    def get_total_podcast_count(self) -> int:
        """Get total number of podcasts"""
        return len([d for d in self.podcasts_dir.iterdir() if d.is_dir()])
        
    def get_video_urls(self, podcast_id: str) -> List[str]:
        """Get list of video URLs for a podcast"""
        video_dir = self.get_podcast_dir(podcast_id) / "videos"
        
        if not video_dir.exists():
            return []
            
        video_files = sorted(
            [f for f in video_dir.glob("*.mp4")],
            key=lambda x: x.name
        )
        
        # Return relative URLs for static serving
        return [f"/static/podcasts/{podcast_id}/videos/{f.name}" for f in video_files]
        
    def get_audio_url(self, podcast_id: str) -> Optional[str]:
        """Get audio URL for a podcast"""
        audio_dir = self.get_podcast_dir(podcast_id) / "audio"
        
        # Look for final audio file
        audio_files = list(audio_dir.glob("*.mp3"))
        if audio_files:
            # Return the first mp3 file found
            return f"/static/podcasts/{podcast_id}/audio/{audio_files[0].name}"
            
        return None
        
    def update_status(self, podcast_id: str, status: PodcastStatus, error: Optional[str] = None):
        """Update podcast generation status"""
        metadata = self.load_metadata(podcast_id)
        if metadata:
            metadata.status = status
            metadata.updated_at = datetime.utcnow()
            if error:
                metadata.error = error
            self.save_metadata(podcast_id, metadata)
            
    def delete_podcast(self, podcast_id: str) -> bool:
        """Delete a podcast and all its files"""
        podcast_dir = self.get_podcast_dir(podcast_id)
        
        if not podcast_dir.exists():
            return False
            
        try:
            import shutil
            shutil.rmtree(podcast_dir)
            logger.info(f"Deleted podcast {podcast_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete podcast {podcast_id}: {e}")
            return False
            
    def cleanup_temp_files(self, older_than_hours: int = 24):
        """Clean up old temporary files"""
        from datetime import timedelta
        import time
        
        cutoff_time = time.time() - (older_than_hours * 3600)
        
        for temp_file in self.temp_dir.glob("*"):
            if temp_file.stat().st_mtime < cutoff_time:
                try:
                    if temp_file.is_dir():
                        import shutil
                        shutil.rmtree(temp_file)
                    else:
                        temp_file.unlink()
                    logger.info(f"Cleaned up temp file: {temp_file}")
                except Exception as e:
                    logger.error(f"Failed to clean up {temp_file}: {e}")
