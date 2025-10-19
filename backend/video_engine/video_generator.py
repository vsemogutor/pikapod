from pathlib import Path
from typing import Dict, List, Optional, Set
from loguru import logger
import re
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError
from functools import partial
import os
from datetime import datetime
import json

from .providers import BaseVideoProvider, HeyGenVideoProvider
from backend.services.storage_manager import StorageManager
from backend.audio_engine.tts_engine import TTSEngine
from backend.utils.media_utils import MediaUtils


class VideoGenerator:
    def __init__(self, storage_manager: StorageManager, provider: Optional[BaseVideoProvider] = None, tts_engine: Optional[TTSEngine] = None, *, max_workers: Optional[int] = None):
        # Provider ---------------------------------------------------------
        self.provider = provider or HeyGenVideoProvider(tts_engine)
        logger.info("Initialized VideoGenerator with provider: {}", self.provider.__class__.__name__)

        self.storage = storage_manager
        self.tts_engine = tts_engine
        # Thread pool size -------------------------------------------------
        self.max_workers = max_workers or min(8, os.cpu_count() or 1)
        logger.info("ThreadPoolExecutor will use {} workers.", self.max_workers)

        # Avatar cache per transcript -------------------------------------
        self._speaker_avatar_map: Dict[str, str] = {}
        
        # Thread pool and state tracking
        self._executor: Optional[ThreadPoolExecutor] = None
        self._is_running = False

    @staticmethod
    def _sanitize_path_component(component: str) -> str:
        component = re.sub(r"[^\w\s-]", "", component)
        component = re.sub(r"\s+", "_", component).strip("_")
        return component[:50] or "untitled"

    def _unique_filename(self, base: Path, title: str, idx: int) -> Path:
        # First try without part number
        candidate = base / f"{idx:02d}_{title}.mp4"
        if not candidate.exists():
            return candidate
            
        # If file exists, add part number
        part = 1
        while True:
            candidate = base / f"{idx:02d}_{title}_part{part}.mp4"
            if not candidate.exists():
                return candidate
            part += 1

    def _process_segment(
        self,
        segment_data: Dict,
        idx: int,
        output_dir: Path,
    ) -> Path:
        title = self._sanitize_path_component(segment_data.get("title", f"segment_{idx + 1}"))
        video_path = self._unique_filename(output_dir, title, idx + 1)

        logger.info(f"Processing segment {idx + 1}: {segment_data.get('title', 'Untitled Segment')}")

        generated_paths = self.provider.generate_video_for_segment(
            segment_dialogues=segment_data.get("dialogues", []),
            speaker_avatar_map=self._speaker_avatar_map,
            output_path=video_path,
            number=idx + 1,
        )
        logger.info(f"Generated video for segment {idx + 1} at {generated_paths}")
        return generated_paths

    def stop(self):
        """Stop all worker threads and clean up resources."""
        if not self._is_running:
            return

        logger.info("Stopping video generation...")
        self._is_running = False

        if self._executor:
            # Cancel all pending futures
            for future in self._executor._futures:
                future.cancel()
            
            # Shutdown the executor
            self._executor.shutdown(wait=False)
            self._executor = None
            
        logger.info("Video generation stopped")

    def generate_video_from_transcript(self, transcript: Dict, transcript_path: Path, content_type: str) -> Path:
        logger.info("Starting video generation for transcript: {}", transcript.get('title', 'Untitled Show'))
        self._is_running = True

        # Output directory -------------------------------------------------
        # Extract podcast_id from transcript path (parent directory name)
        podcast_id = transcript_path.parent.name
        temp_output_dir = self.storage.base_dir / "videos_temp" / podcast_id
        final_output_dir = self.storage.get_podcast_dir(podcast_id) / "videos"
        temp_output_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Using temporary output directory: {}", temp_output_dir)

        # Speaker → avatar map (one per transcript) -----------------------
        self._speaker_avatar_map.clear()
        used_avatars: Set[str] = set()

        for speaker in transcript.get("speakers", []):
            name = speaker.get("name")
            if not name:
                logger.warning("Speaker without name found; skipping.")
                continue
            avatar_id = self.provider.select_avatar(speaker, used_avatars)
            self._speaker_avatar_map[name] = avatar_id
            used_avatars.add(avatar_id)
            logger.info("Selected avatar '{}' for speaker '{}'.", avatar_id, name)

        # Parallel segment processing -------------------------------------
        segments = transcript.get("segments", [])
        video_files: List[Dict] = []  # Store video file info for playlist

        worker = partial(self._process_segment, output_dir=temp_output_dir)
        
        try:
            self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
            future_to_idx = {self._executor.submit(worker, seg, i): i for i, seg in enumerate(segments)}

            for future in as_completed(future_to_idx):
                if not self._is_running:
                    break
                    
                idx = future_to_idx[future]
                try:
                    # Reduced timeout to 5 minutes for better responsiveness
                    result = future.result(timeout=300)
                    if result:
                        # Store video file info for playlist
                        for video_path in result:
                            video_files.append({
                                "file": video_path.name,
                                "duration": MediaUtils.get_video_duration(video_path),
                                "number": idx + 1
                            })
                except TimeoutError:
                    logger.error("Segment {} timed out.", idx + 1)
                except Exception as exc:
                    logger.exception("Error processing segment {}", idx + 1)
        finally:
            self._is_running = False
            if self._executor:
                self._executor.shutdown(wait=False)
                self._executor = None

        if len(video_files) == 0:
            logger.error("No videos generated for transcript: {}", transcript_path)
            raise Exception("No videos generated for transcript")

        # Move files from temp to final directory
        if temp_output_dir.exists():            
            final_output_dir.mkdir(parents=True, exist_ok=True)
            
            # Create playlist.json with the new structure
            playlist_data = {
                "files": sorted(video_files, key=lambda x: x["number"]),
                "generation_date": datetime.now().isoformat(),
                "type": content_type,  # This should be configurable based on the show type
                "duration": sum(f["duration"] for f in video_files),
                "transcript_file": str(transcript_path.relative_to(self.storage.base_dir.parent)),
                "show_name": transcript.get("title", "Untitled Show")
            }
            
            # Move all files to final directory
            for file in temp_output_dir.glob("*"):
                if file.is_file():
                    target_path = final_output_dir / file.name
                    file.rename(target_path)
                    logger.info("Moved {} to final directory {}", file.name, target_path)
            
            # Write playlist.json to final directory
            playlist_path = final_output_dir / "playlist.json"
            playlist_path.write_text(json.dumps(playlist_data, indent=2), encoding="utf-8")
            logger.info("Created playlist.json in final directory")
            
            # Clean up temp directory
            temp_output_dir.rmdir()
            logger.info("Cleaned up temporary directory")
        else:
            logger.error("Temporary directory does not exist: {}", temp_output_dir)

        logger.info("Video generation completed for {} transcript.", transcript_path)
        return final_output_dir
