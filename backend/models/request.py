from pydantic import BaseModel, Field
from typing import Optional, Dict, Any

class CallInStartRequest(BaseModel):
    podcast_id: str = Field(..., description="ID of the podcast to call into")
    character_id: str = Field(..., description="Character to talk with")
    user_name: Optional[str] = Field("Caller", description="Name of the caller")

class CallInStartResponse(BaseModel):
    session_id: str
    websocket_url: str
    character_info: Dict[str, Any]

class GenerationProgressUpdate(BaseModel):
    podcast_id: str
    status: str
    progress: float = Field(ge=0, le=100)
    message: str
    current_step: Optional[str] = None
    
class ErrorResponse(BaseModel):
    detail: str
    error_code: Optional[str] = None
