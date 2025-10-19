from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from typing import Optional
import re

from backend.models.podcast import (
    PodcastRequest, PodcastResponse, PodcastListResponse, 
    PodcastDetailResponse, PodcastStatus, PodcastSegment
)
from backend.models.request import ErrorResponse
from backend.core.dependencies import get_storage_manager, get_podcast_generator
from backend.services.storage_manager import StorageManager
from backend.services.podcast_generator import PodcastGenerator

router = APIRouter()

def _sanitize_path_component(component: str) -> str:
    """Sanitize a string to be safe for use in file paths"""
    component = re.sub(r"[^\w\s-]", "", component)
    component = re.sub(r"\s+", "_", component).strip("_")
    return component[:50] or "untitled"

@router.post("/generate", response_model=PodcastResponse)
async def generate_podcast(
    request: PodcastRequest,
    background_tasks: BackgroundTasks,
    storage: StorageManager = Depends(get_storage_manager),
    generator: PodcastGenerator = Depends(get_podcast_generator)
):
    """Generate a new podcast based on the provided prompt and settings"""
    try:
        # Create initial podcast entry
        podcast_id = storage.generate_podcast_id()
        metadata = generator.create_initial_metadata(podcast_id, request)
        
        # Save initial metadata
        storage.create_podcast_structure(podcast_id)
        storage.save_metadata(podcast_id, metadata)
        
        # Start generation in background
        background_tasks.add_task(
            generator.generate_podcast_async,
            podcast_id,
            request
        )
        
        # Return immediate response
        return PodcastResponse(
            id=podcast_id,
            title=metadata.title,
            status=metadata.status,
            characters=metadata.characters,
            created_at=metadata.created_at,
            error=None
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/", response_model=PodcastListResponse)
async def list_podcasts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    storage: StorageManager = Depends(get_storage_manager)
):
    """List all generated podcasts with pagination"""
    try:
        podcasts = storage.list_podcasts(page, page_size)
        total = storage.get_total_podcast_count()
        
        # Convert to response format
        podcast_responses = []
        for podcast in podcasts:
            # Get URLs for completed podcasts
            video_urls = None
            audio_url = None
            transcript_url = None
            playlist_url = None
            
            if podcast.status == PodcastStatus.COMPLETED:
                video_urls = storage.get_video_urls(podcast.id)
                audio_url = storage.get_audio_url(podcast.id)
                transcript_url = f"/api/podcasts/{podcast.id}/transcript"
                playlist_url = f"/api/podcasts/{podcast.id}/playlist"
            
            podcast_responses.append(PodcastResponse(
                id=podcast.id,
                title=podcast.title,
                status=podcast.status,
                characters=podcast.characters,
                created_at=podcast.created_at,
                video_urls=video_urls,
                audio_url=audio_url,
                transcript_url=transcript_url,
                playlist_url=playlist_url,
                error=podcast.error
            ))
        
        return PodcastListResponse(
            podcasts=podcast_responses,
            total=total,
            page=page,
            page_size=page_size
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{podcast_id}", response_model=PodcastDetailResponse)
async def get_podcast_detail(
    podcast_id: str,
    storage: StorageManager = Depends(get_storage_manager)
):
    """Get detailed information about a specific podcast"""
    metadata = storage.load_metadata(podcast_id)
    
    if not metadata:
        raise HTTPException(status_code=404, detail="Podcast not found")
    
    try:
        # Load additional data
        transcript = storage.load_transcript(podcast_id)
        playlist = storage.load_playlist(podcast_id)
        
        # Parse segments from transcript
        segments = None
        if transcript and "segments" in transcript:
            segments = []
            for idx, seg in enumerate(transcript["segments"]):
                title = seg.get("title", f"Segment {idx + 1}")
                sanitized_title = _sanitize_path_component(title)
                segments.append(PodcastSegment(
                    number=idx + 1,
                    title=title,
                    duration=seg.get("duration", 0),
                    video_file=f"/static/podcasts/{podcast_id}/videos/{idx+1:02d}_{sanitized_title}.mp4",
                    dialogues=seg.get("dialogues", [])
                ))
        
        return PodcastDetailResponse(
            metadata=metadata,
            segments=segments,
            transcript=transcript,
            playlist=playlist
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{podcast_id}/transcript")
async def get_podcast_transcript(
    podcast_id: str,
    storage: StorageManager = Depends(get_storage_manager)
):
    """Get the transcript/script for a podcast"""
    transcript = storage.load_transcript(podcast_id)
    
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found")
    
    return transcript

@router.get("/{podcast_id}/playlist")
async def get_podcast_playlist(
    podcast_id: str,
    storage: StorageManager = Depends(get_storage_manager)
):
    """Get the video playlist for a podcast"""
    playlist = storage.load_playlist(podcast_id)
    
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    return playlist

@router.get("/{podcast_id}/status")
async def get_podcast_status(
    podcast_id: str,
    storage: StorageManager = Depends(get_storage_manager)
):
    """Get the current generation status of a podcast"""
    metadata = storage.load_metadata(podcast_id)
    
    if not metadata:
        raise HTTPException(status_code=404, detail="Podcast not found")
    
    return {
        "id": podcast_id,
        "status": metadata.status,
        "error": metadata.error,
        "updated_at": metadata.updated_at
    }

@router.delete("/{podcast_id}")
async def delete_podcast(
    podcast_id: str,
    storage: StorageManager = Depends(get_storage_manager)
):
    """Delete a podcast and all its associated files"""
    success = storage.delete_podcast(podcast_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="Podcast not found")
    
    return {"message": "Podcast deleted successfully"}
