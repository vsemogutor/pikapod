from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from typing import Dict
import uuid
from loguru import logger

from backend.models.request import CallInStartRequest, CallInStartResponse
from backend.core.dependencies import get_callin_manager, get_storage_manager
from backend.services.callin_manager import CallInManager
from backend.services.storage_manager import StorageManager

router = APIRouter()

# Store active WebSocket connections
active_connections: Dict[str, WebSocket] = {}

@router.post("/start", response_model=CallInStartResponse)
async def start_callin_session(
    request: CallInStartRequest,
    callin_manager: CallInManager = Depends(get_callin_manager),
    storage: StorageManager = Depends(get_storage_manager)
):
    """Start a new call-in session with a podcast character"""
    try:
        # Verify podcast exists
        metadata = storage.load_metadata(request.podcast_id)
        if not metadata:
            raise HTTPException(status_code=404, detail="Podcast not found")
        
        # Verify character is in the podcast
        character_in_podcast = any(
            c.id == request.character_id 
            for c in metadata.characters
        )
        if not character_in_podcast:
            raise HTTPException(status_code=400, detail="Character not in this podcast")
        
        # Create session
        session_id = str(uuid.uuid4())
        character_info = next(
            (c for c in metadata.characters if c.id == request.character_id),
            None
        )
        
        # Initialize ElevenLabs conversational avatar session
        await callin_manager.create_session(
            session_id=session_id,
            character_id=request.character_id,
            user_name=request.user_name
        )
        
        return CallInStartResponse(
            session_id=session_id,
            websocket_url=f"/api/callin/ws/{session_id}",
            character_info=character_info.model_dump() if character_info else {}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to start call-in session: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.websocket("/ws/{session_id}")
async def callin_websocket(
    websocket: WebSocket,
    session_id: str,
    callin_manager: CallInManager = Depends(get_callin_manager)
):
    """WebSocket endpoint for real-time call-in communication"""
    await websocket.accept()
    active_connections[session_id] = websocket
    
    try:
        # Validate session exists
        if not await callin_manager.validate_session(session_id):
            await websocket.send_json({
                "type": "error",
                "message": "Invalid session"
            })
            await websocket.close()
            return
        
        # Send initial connection message
        await websocket.send_json({
            "type": "connected",
            "message": "Connected to call-in session"
        })
        
        # Handle bidirectional communication
        await callin_manager.handle_websocket_session(
            session_id=session_id,
            websocket=websocket
        )
        
    except WebSocketDisconnect:
        logger.info(f"Call-in session {session_id} disconnected")
    except Exception as e:
        logger.error(f"WebSocket error for session {session_id}: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e)
            })
        except:
            # WebSocket might already be closed
            pass
    finally:
        # Clean up
        if session_id in active_connections:
            del active_connections[session_id]
        await callin_manager.end_session(session_id)

@router.post("/{session_id}/end")
async def end_callin_session(
    session_id: str,
    callin_manager: CallInManager = Depends(get_callin_manager)
):
    """End an active call-in session"""
    try:
        success = await callin_manager.end_session(session_id)
        
        # Even if session doesn't exist, return success (idempotent)
        # This handles cases where the session was already ended via WebSocket
        
        # Close WebSocket if active
        if session_id in active_connections:
            websocket = active_connections[session_id]
            try:
                await websocket.send_json({
                    "type": "session_ended",
                    "message": "Call-in session has ended"
                })
                await websocket.close()
            except:
                pass  # WebSocket might already be closed
            del active_connections[session_id]
        
        return {"message": "Call-in session ended successfully" if success else "Session already ended"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to end call-in session: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions/active")
async def get_active_sessions(
    callin_manager: CallInManager = Depends(get_callin_manager)
):
    """Get list of active call-in sessions"""
    try:
        sessions = await callin_manager.get_active_sessions()
        return {"active_sessions": sessions}
    except Exception as e:
        logger.error(f"Failed to get active sessions: {e}")
        raise HTTPException(status_code=500, detail=str(e))
