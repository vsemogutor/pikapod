from pathlib import Path
from typing import Optional, Tuple
import hashlib
import subprocess
from loguru import logger

def get_file_hash(file_path: str) -> str:
    """Calculate SHA-256 hash of a file and return first 8 characters."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(block)
    return sha256_hash.hexdigest()[:8]

def cleanup_old_versions(video_dir: Path, base_name: str):
    """Remove old versions of video files for the same audio."""
    pattern = f"{base_name}_*.mp4"
    for file in video_dir.glob(pattern):
        try:
            file.unlink()
            logger.info(f"Removed old version: {file.name}")
        except Exception as e:
            logger.error(f"Error removing old version {file.name}: {e}")

def create_video_from_audio(
    audio_path: str,
    output_path: str,
    image_path: Optional[str] = None,
    duration: Optional[float] = None,
    size: Tuple[int, int] = (1280, 720),
) -> str:
    """
    Convert an audio file to a video with either a static image or solid-color background.
    Handles versioning and cleanup of old versions.
    
    Args:
        audio_path:  Path to the input audio file.
        output_path: Path where the output video will be saved.
        image_path:  Path to the static image to use as background (optional).
        duration:    Duration of the video in seconds (optional; defaults to audio length).
        size:        Resolution for the output video if no image is provided.
    
    Returns:
        Path to the created video file.
    """
    try:
        audio_path = Path(audio_path)
        output_path = Path(output_path)
        
        # Versioning based on audio hash
        audio_hash = get_file_hash(str(audio_path))
        base_name = audio_path.stem
        video_dir = output_path.parent
        new_video = video_dir / f"{base_name}_{audio_hash}.mp4"

        # If up-to-date video exists, skip re-creation
        if new_video.exists() and new_video.stat().st_mtime > audio_path.stat().st_mtime:
            logger.info(f"Video already exists and is up to date: {new_video.name}")
            return str(new_video)

        # Clean out any old versions
        cleanup_old_versions(video_dir, base_name)

        # Prepare ffmpeg command
        cmd = [
            "ffmpeg", "-y",  # Overwrite output file if exists
            "-loop", "1",    # Loop the image
            "-framerate", "24",  # Standard framerate
        ]

        # Add image or color source
        if image_path:
            cmd.extend(["-i", str(image_path)])
        else:
            # Use FFmpeg's color source directly
            cmd.extend([
                "-f", "lavfi",
                "-i", f"color=c=black:s={size[0]}x{size[1]}:d=1"
            ])

        # Add audio input
        cmd.extend([
            "-i", str(audio_path),
            "-c:v", "libx264",
            "-tune", "stillimage",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest"  # Finish encoding when the shortest input stream ends
        ])

        # Add duration if specified
        if duration is not None:
            cmd.extend(["-t", str(duration)])

        # Add output file
        cmd.append(str(new_video))

        # Execute ffmpeg command
        result = subprocess.run(cmd, check=True, capture_output=True)
        if result.returncode != 0:
            raise Exception(f"FFmpeg failed: {result.stderr.decode()}")

        logger.info(f"Successfully created video at {new_video}")
        return str(new_video)

    except Exception as e:
        logger.error(f"Error creating video: {e}")
        raise