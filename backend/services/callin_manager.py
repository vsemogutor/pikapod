import asyncio
import json
import base64
from typing import Dict, Optional, List
from datetime import datetime
from loguru import logger
import aiohttp
import websockets
from fastapi import WebSocket
import os

from backend.core.config import settings
from backend.services.elevenlabs_agent_manager import ElevenLabsAgentManager

class CallInSession:
    """Represents an active call-in session"""
    def __init__(self, session_id: str, character_id: str, user_name: str):
        self.session_id = session_id
        self.character_id = character_id
        self.user_name = user_name
        self.created_at = datetime.utcnow()
        self.elevenlabs_ws: Optional[websockets.WebSocketClientProtocol] = None
        self.is_active = True
        self.client_ws: Optional[WebSocket] = None

class CallInManager:
    """Manages call-in sessions with ElevenLabs conversational avatars"""
    
    def __init__(self):
        self.sessions: Dict[str, CallInSession] = {}
        self.elevenlabs_api_key = settings.ELEVENLABS_API_KEY
        self.elevenlabs_base_url = "https://api.elevenlabs.io/v1"
        self.agent_manager = ElevenLabsAgentManager()
        
    async def create_session(self, session_id: str, character_id: str, user_name: str) -> CallInSession:
        """Create a new call-in session"""
        session = CallInSession(session_id, character_id, user_name)
        self.sessions[session_id] = session
        
        # Get WebSocket URL for the character's agent
        ws_url = await self.agent_manager.get_agent_websocket_url(character_id)
        if ws_url:
            logger.info(f"Created call-in session {session_id} for character {character_id}")
        else:
            logger.error(f"Failed to get WebSocket URL for character {character_id}")
        
        return session
        
    async def validate_session(self, session_id: str) -> bool:
        """Check if a session exists and is active"""
        session = self.sessions.get(session_id)
        return session is not None and session.is_active
        
    async def handle_websocket_session(self, session_id: str, websocket: WebSocket):
        """Handle WebSocket communication for a call-in session"""
        session = self.sessions.get(session_id)
        if not session:
            return
            
        session.client_ws = websocket
        logger.info(f"Starting WebSocket handler for session {session_id}")
        
        try:
            # Send initial greeting
            await websocket.send_json({
                "type": "greeting",
                "message": f"Hello {session.user_name}! Connecting you to the hosts...",
                "character_id": session.character_id
            })
            
            # Send ringing status
            await websocket.send_json({
                "type": "status",
                "message": "ringing"
            })
            
            # Get agent embed URL or configuration
            embed_url = await self.agent_manager.get_agent_websocket_url(session.character_id)
            if not embed_url:
                # Check if agent exists
                agent_id = self.agent_manager.get_agent_id(session.character_id)
                if not agent_id:
                    raise Exception(f"No conversational agent exists for this character. Please ensure ElevenLabs is configured.")
                else:
                    raise Exception("Failed to get agent connection. Please try again.")
            
            # Send connected status first
            await websocket.send_json({
                "type": "status",
                "message": "connected",
                "character_id": session.character_id
            })
            
            # Send embed URL to frontend for iframe integration
            await websocket.send_json({
                "type": "embed_url",
                "url": embed_url,
                "message": "Use this URL to embed the ElevenLabs conversation widget",
                "iframe_config": {
                    "width": "100%",
                    "height": "600px",
                    "allow": "microphone",
                    "frameborder": "0"
                }
            })
            
            # For now, we'll need to use the ElevenLabs widget embed
            # Direct WebSocket connection is not supported by their API
            logger.info(f"Sent embed URL for session {session_id}: {embed_url}")
            
            # Keep the connection alive for status updates
            while session.is_active:
                try:
                    data = await websocket.receive_json()
                    if data.get("type") == "end_call":
                        logger.info(f"Client requested to end call in session {session_id}")
                        break
                    elif data.get("type") == "ping":
                        await websocket.send_json({"type": "pong"})
                except Exception as e:
                    # Connection closed or other error
                    if "WebSocket" in str(e) or "connection" in str(e).lower():
                        logger.info(f"WebSocket connection closed for session {session_id}")
                    else:
                        logger.error(f"Error receiving WebSocket message: {e}")
                    break
                    
        except Exception as e:
            logger.error(f"WebSocket error in session {session_id}: {e}")
            try:
                await websocket.send_json({
                    "type": "error",
                    "message": str(e)
                })
            except:
                # WebSocket might already be closed
                pass
        finally:
            session.client_ws = None
            session.is_active = False
            logger.info(f"WebSocket handler ended for session {session_id}")
            
    async def _relay_client_to_elevenlabs(self, session: CallInSession):
        """Relay messages from client to ElevenLabs"""
        try:
            while session.is_active and session.client_ws and session.elevenlabs_ws:
                # Receive from client
                data = await session.client_ws.receive_json()
                
                if data.get("type") == "audio":
                    # Forward audio data to ElevenLabs
                    audio_bytes = base64.b64decode(data.get("audio", ""))
                    await session.elevenlabs_ws.send(audio_bytes)
                    
                elif data.get("type") == "end_call":
                    logger.info(f"Client requested to end call in session {session.session_id}")
                    break
                    
                elif data.get("type") == "ping":
                    await session.client_ws.send_json({"type": "pong"})
                    
        except Exception as e:
            logger.error(f"Error in client to ElevenLabs relay: {e}")
            
    async def _relay_elevenlabs_to_client(self, session: CallInSession):
        """Relay audio from ElevenLabs to client"""
        try:
            while session.is_active and session.client_ws and session.elevenlabs_ws:
                # Receive audio from ElevenLabs
                message = await session.elevenlabs_ws.recv()
                
                if isinstance(message, bytes):
                    # Convert audio bytes to base64 and send to client
                    audio_base64 = base64.b64encode(message).decode('utf-8')
                    await session.client_ws.send_json({
                        "type": "audio_response",
                        "audio": audio_base64,
                        "character_id": session.character_id
                    })
                elif isinstance(message, str):
                    # Handle text messages (metadata, events, etc.)
                    try:
                        data = json.loads(message)
                        # Forward relevant events to client
                        if data.get("type") in ["transcript", "user_transcript"]:
                            await session.client_ws.send_json({
                                "type": "transcript",
                                "text": data.get("text", ""),
                                "is_user": data.get("type") == "user_transcript"
                            })
                    except json.JSONDecodeError:
                        logger.warning(f"Received non-JSON text from ElevenLabs: {message}")
                        
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"ElevenLabs connection closed for session {session.session_id}")
        except Exception as e:
            logger.error(f"Error in ElevenLabs to client relay: {e}")
        
    async def end_session(self, session_id: str) -> bool:
        """End a call-in session"""
        session = self.sessions.get(session_id)
        if not session:
            return False
            
        session.is_active = False
        
        # Close WebSocket connections
        if session.elevenlabs_ws:
            await session.elevenlabs_ws.close()
        if session.client_ws:
            try:
                await session.client_ws.send_json({
                    "type": "session_ended",
                    "message": "Call ended"
                })
            except:
                # WebSocket might already be closed
                pass
            
        # Remove from active sessions
        del self.sessions[session_id]
        
        logger.info(f"Ended call-in session {session_id}")
        return True
        
    async def get_active_sessions(self) -> List[Dict]:
        """Get list of active sessions"""
        return [
            {
                "session_id": session.session_id,
                "character_id": session.character_id,
                "user_name": session.user_name,
                "created_at": session.created_at.isoformat(),
                "is_active": session.is_active
            }
            for session in self.sessions.values()
            if session.is_active
        ]
        
    async def initialize(self):
        """Initialize the call-in manager and create agents"""
        await self.agent_manager.initialize()
