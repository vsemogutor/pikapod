import json
import asyncio
from typing import Dict, Optional, Any
from pathlib import Path
from loguru import logger
import httpx
from datetime import datetime

from ..core.config import settings
from ..characters import CharacterManager, Character


class ElevenLabsAgentManager:
    """Manages ElevenLabs conversational AI agents for characters"""
    
    def __init__(self):
        self.api_key = settings.ELEVENLABS_API_KEY
        self.base_url = "https://api.elevenlabs.io/v1"
        # Use the existing data directory in the backend folder
        self.agents_file = Path(__file__).parent.parent / "data" / "elevenlabs_agents.json"
        self.agents_file.parent.mkdir(parents=True, exist_ok=True)
        self.character_manager = CharacterManager()
        self.agents: Dict[str, str] = {}  # character_id -> agent_id mapping
        self.headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json"
        }

        self.conversation_llm = "gemini-2.5-flash"  # Using Gemini since API key is already configured
        
    async def initialize(self):
        """Initialize agents for all characters at startup"""
        if not self.api_key:
            logger.warning("ElevenLabs API key not configured - call-in feature will not work")
            return
            
        logger.info("Initializing ElevenLabs conversational agents...")
        
        # Load existing agents
        self._load_agents()
        
        # Create agents for characters that don't have one
        created_count = 0
        failed_count = 0
        
        for character in self.character_manager.characters:
            if character.enabled and character.id not in self.agents:
                try:
                    await self._create_agent_for_character(character)
                    created_count += 1
                except Exception as e:
                    logger.error(f"Failed to create agent for {character.name}: {e}")
                    failed_count += 1
                    
        # Save updated agents mapping
        self._save_agents()
        
        logger.info(f"Initialized {len(self.agents)} conversational agents (created: {created_count}, failed: {failed_count})")
        
    def _load_agents(self):
        """Load existing agent mappings from file"""
        if self.agents_file.exists():
            try:
                with open(self.agents_file, 'r') as f:
                    self.agents = json.load(f)
                logger.info(f"Loaded {len(self.agents)} existing agent mappings")
            except Exception as e:
                logger.error(f"Failed to load agents file: {e}")
                self.agents = {}
        
    def _save_agents(self):
        """Save agent mappings to file"""
        try:
            with open(self.agents_file, 'w') as f:
                json.dump(self.agents, f, indent=2)
            logger.info("Saved agent mappings")
        except Exception as e:
            logger.error(f"Failed to save agents file: {e}")
            
    async def _create_agent_for_character(self, character: Character):
        """Create a conversational agent for a character"""
        logger.info(f"Creating conversational agent for {character.name}")
        
        # Get the character's voice ID from ElevenLabs
        voice_id = await self._get_or_create_voice(character)
        if not voice_id:
            logger.error(f"Failed to get voice for {character.name}")
            return
        
        logger.info(f"Creating agent for {character.name} with voice_id: {voice_id}")
            
        # Create the conversational agent
        agent_config = {
            "name": f"{character.name} - Pikapod Host",
            "conversation_config": {
                "agent": {
                    "prompt": {
                        "prompt": self._build_agent_prompt(character),
                        "llm": self.conversation_llm
                    },
                    "first_message": f"Hi! I'm {character.name}. Great to have you on the show! What would you like to talk about?",
                    "language": "en"
                },
                "tts": {
                    "voice_id": voice_id,
                    "model_id": "eleven_turbo_v2",
                    "stability": 0.5,
                    "similarity_boost": 0.75,
                    "optimize_streaming_latency": 3
                },
                "turn": {
                    "mode": "turn",
                    "turn_timeout": 10
                }
            },
            "platform_settings": {
                "auth": {
                    "enable_auth": False,
                    "allowlist": []
                }
            }
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/convai/agents/create",
                    headers=self.headers,
                    json=agent_config,
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    data = response.json()
                    agent_id = data.get("agent_id")
                    self.agents[character.id] = agent_id
                    logger.info(f"Created agent {agent_id} for {character.name}")
                else:
                    logger.error(f"Failed to create agent for {character.name}: {response.text}")
                    
        except Exception as e:
            logger.error(f"Error creating agent for {character.name}: {e}")
            
    async def _get_or_create_voice(self, character: Character) -> Optional[str]:
        """Get the ElevenLabs voice ID for a character"""
        # First, check if the character already has a voice configured
        # Read voice config directly to avoid import issues
        try:
            voices_config_path = Path(__file__).parent.parent.parent / "config" / "voices_config.json"
            with open(voices_config_path, 'r') as f:
                voices_config = json.load(f)
            
            if character.voice_name in voices_config:
                voice_data = voices_config[character.voice_name]
                voice_id = voice_data.get("provider_ids", {}).get("elevenlabs")
                if voice_id:
                    logger.info(f"Using configured voice for {character.name}: {character.voice_name} (ID: {voice_id})")
                    return voice_id
                else:
                    logger.warning(f"Voice {character.voice_name} doesn't have ElevenLabs ID")
            else:
                logger.warning(f"Voice {character.voice_name} not found in voices_config.json")
        except Exception as e:
            logger.error(f"Failed to load voice config: {e}")
                
        # If no voice configured, use a default based on gender
        # Using Eric as default since Rachel/Adam don't exist in this account
        default_voices = {
            "female": "cjVigY5qzO86Huf0OWal",  # Eric (no female default available)
            "male": "cjVigY5qzO86Huf0OWal"      # Eric
        }
        
        default_voice = default_voices.get(character.gender, default_voices["male"])
        logger.info(f"Using default {character.gender} voice for {character.name}: {default_voice}")
        return default_voice
        
    def _build_agent_prompt(self, character: Character) -> str:
        """Build the system prompt for the conversational agent"""
        prompt = f"""You are {character.name}, a podcast host on Pikapod.

Character Profile:
- Role: {character.role}
- Description: {character.description}
- Personality: {character.personality}
- Background: {character.backstory}

Voice and Speaking Style:
{character.voice_description}

Relationships and Dynamics:
{character.relationships}

Behavioral Guidelines:
1. Stay in character at all times
2. Speak naturally as if you're on a live podcast
3. Be engaging and conversational
4. Reference your background and experiences when relevant
5. Show your unique personality traits
6. React authentically based on your character
7. Keep responses concise and natural for conversation

Remember: You're having a live conversation with a podcast listener who has called in. Be yourself - {character.name} - and engage naturally!"""
        
        return prompt
        
    def get_agent_id(self, character_id: str) -> Optional[str]:
        """Get the agent ID for a character"""
        return self.agents.get(character_id)
        
    async def get_agent_websocket_url(self, character_id: str) -> Optional[str]:
        """Get the embed URL for the ElevenLabs agent widget"""
        agent_id = self.get_agent_id(character_id)
        if not agent_id:
            return None
            
        # ElevenLabs conversational agents can be accessed via their widget
        # The widget handles all WebSocket connections internally
        # Using deploy URL for public agent access
        widget_url = f"https://elevenlabs.io/app/agents/deploy/{agent_id}"
        logger.info(f"Generated widget URL for agent {agent_id}: {widget_url}")
        return widget_url
            
    async def update_agent(self, character_id: str):
        """Update an agent's configuration if the character has changed"""
        character = self.character_manager.get_character_by_id(character_id)
        if not character:
            return
            
        agent_id = self.get_agent_id(character_id)
        if not agent_id:
            # Create new agent if it doesn't exist
            await self._create_agent_for_character(character)
            return
            
        # Update existing agent
        update_config = {
            "conversation_config": {
                "agent": {
                    "prompt": {
                        "prompt": self._build_agent_prompt(character)
                    }
                }
            }
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.patch(
                    f"{self.base_url}/convai/agents/{agent_id}",
                    headers=self.headers,
                    json=update_config,
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    logger.info(f"Updated agent {agent_id} for {character.name}")
                else:
                    logger.error(f"Failed to update agent: {response.text}")
                    
        except Exception as e:
            logger.error(f"Error updating agent: {e}")
