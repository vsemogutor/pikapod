from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class PodcastStatus(str, Enum):
    PENDING = "pending"
    GENERATING_SCRIPT = "generating_script"
    GENERATING_AUDIO = "generating_audio"
    GENERATING_VIDEO = "generating_video"
    COMPLETED = "completed"
    FAILED = "failed"

class PodcastRequest(BaseModel):
    prompt: str = Field(..., description="Description of the podcast topic and style")
    character_ids: List[str] = Field(..., description="List of character IDs to include as hosts")
    length_minutes: int = Field(default=3, ge=1, le=10, description="Desired length in minutes")
    title: Optional[str] = Field(None, description="Optional custom title for the podcast")
    
    class Config:
        json_schema_extra = {
            "example": {
                "prompt": "Create a tech podcast discussing the latest AI breakthroughs with humor and insights",
                "character_ids": ["Maya_Chen", "Ben_Rodrigues"],
                "length_minutes": 5,
                "title": "AI Revolution: Breaking Down the Latest Breakthroughs"
            }
        }

class CharacterInfo(BaseModel):
    id: str
    name: str
    role: str
    description: str
    avatar_id: Optional[str] = None
    voice_id: Optional[str] = None

class PodcastSegment(BaseModel):
    number: int
    title: str
    duration: float
    video_file: Optional[str] = None
    dialogues: List[Dict[str, Any]]

class PodcastMetadata(BaseModel):
    id: str
    title: str
    prompt: str
    status: PodcastStatus
    characters: List[CharacterInfo]
    length_minutes: int
    actual_duration: Optional[float] = None
    created_at: datetime
    updated_at: datetime
    generation_time_seconds: Optional[float] = None
    error: Optional[str] = None
    
class PodcastResponse(BaseModel):
    id: str
    title: str
    status: PodcastStatus
    characters: List[CharacterInfo]
    created_at: datetime
    video_urls: Optional[List[str]] = None
    audio_url: Optional[str] = None
    transcript_url: Optional[str] = None
    playlist_url: Optional[str] = None
    error: Optional[str] = None
    
class PodcastListResponse(BaseModel):
    podcasts: List[PodcastResponse]
    total: int
    page: int
    page_size: int

class PodcastDetailResponse(BaseModel):
    metadata: PodcastMetadata
    segments: Optional[List[PodcastSegment]] = None
    transcript: Optional[Dict[str, Any]] = None
    playlist: Optional[Dict[str, Any]] = None
