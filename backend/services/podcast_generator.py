import asyncio
import json
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
from loguru import logger
import time

# Add parent src to path to access existing modules
parent_path = Path(__file__).parent.parent.parent / "src"
if str(parent_path) not in sys.path:
    sys.path.insert(0, str(parent_path))

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field

from backend.models.podcast import PodcastRequest, PodcastMetadata, PodcastStatus, CharacterInfo
from backend.services.storage_manager import StorageManager
from backend.characters import CharacterManager
from backend.llm_provider import LLMProvider
from backend.audio_engine.tts_engine import TTSEngine
from backend.video_engine.video_generator import VideoGenerator
from backend.utils.path_manager import PathManager
from backend.video_engine.providers import HeyGenVideoProvider

# Define the state for our workflow
class PodcastGenerationState(BaseModel):
    request: PodcastRequest
    podcast_id: str
    characters: List[Dict[str, Any]] = Field(default_factory=list)
    outline: Optional[Dict[str, Any]] = None
    segments: List[Dict[str, Any]] = Field(default_factory=list)
    transcript: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    current_step: str = "initializing"
    
    class Config:
        arbitrary_types_allowed = True

class PodcastGenerator:
    """Generates podcast scripts and videos using LangGraph workflow"""
    
    def __init__(self, storage_manager: StorageManager):
        self.storage = storage_manager
        self.character_manager = CharacterManager()
        self.llm = LLMProvider()
        
        # Build the workflow graph
        self.workflow = self._build_workflow()
        
    def _build_workflow(self) -> StateGraph:
        """Build the LangGraph workflow for podcast generation"""
        workflow = StateGraph(PodcastGenerationState)
        
        # Add nodes
        workflow.add_node("analyze_request", self._analyze_request)
        workflow.add_node("select_characters", self._select_characters)
        workflow.add_node("generate_outline", self._generate_outline)
        workflow.add_node("write_segments", self._write_segments)
        workflow.add_node("add_effects", self._add_effects)
        workflow.add_node("generate_media", self._generate_media)
        
        # Add edges
        workflow.add_edge("analyze_request", "select_characters")
        workflow.add_edge("select_characters", "generate_outline")
        workflow.add_edge("generate_outline", "write_segments")
        workflow.add_edge("write_segments", "add_effects")
        workflow.add_edge("add_effects", "generate_media")
        workflow.add_edge("generate_media", END)
        
        # Set entry point
        workflow.set_entry_point("analyze_request")
        
        return workflow.compile()
        
    def create_initial_metadata(self, podcast_id: str, request: PodcastRequest) -> PodcastMetadata:
        """Create initial metadata for a new podcast"""
        # Get character info
        characters = []
        for char_id in request.character_ids:
            char = self.character_manager.get_character_by_id(char_id)
            if char:
                characters.append(CharacterInfo(
                    id=char.id,
                    name=char.name,
                    role=char.role,
                    description=char.description,
                    avatar_id=char.avatar_name,
                    voice_id=char.voice_name
                ))
                
        return PodcastMetadata(
            id=podcast_id,
            title=request.title or "Untitled Podcast",
            prompt=request.prompt,
            status=PodcastStatus.PENDING,
            characters=characters,
            length_minutes=request.length_minutes,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
    async def generate_podcast_async(self, podcast_id: str, request: PodcastRequest):
        """Generate podcast asynchronously"""
        start_time = time.time()
        
        try:
            # Update status to generating script
            self.storage.update_status(podcast_id, PodcastStatus.GENERATING_SCRIPT)
            
            # Create initial state
            initial_state = PodcastGenerationState(
                request=request,
                podcast_id=podcast_id
            )
            
            # Run the workflow
            workflow_result = await self.workflow.ainvoke(initial_state)
            
            # Handle the case where workflow returns a dict instead of state object
            if isinstance(workflow_result, dict):
                # Extract the state from the dict if needed
                final_state = workflow_result.get('state', workflow_result)
                # If it's still a dict, try to reconstruct the state
                if isinstance(final_state, dict) and not hasattr(final_state, 'transcript'):
                    # The workflow might have failed, check for error
                    if 'error' in final_state:
                        raise Exception(f"Workflow failed: {final_state.get('error')}")
                    # Try to get the transcript from the storage
                    transcript_data = self.storage.load_transcript(podcast_id)
                    if transcript_data:
                        initial_state.transcript = transcript_data
                        final_state = initial_state
                    else:
                        raise Exception("Workflow completed but no transcript was generated")
            else:
                final_state = workflow_result
            
            # Update final metadata
            metadata = self.storage.load_metadata(podcast_id)
            if metadata and hasattr(final_state, 'transcript'):
                metadata.status = PodcastStatus.COMPLETED
                metadata.generation_time_seconds = time.time() - start_time
                metadata.actual_duration = self._calculate_duration(final_state.transcript)
                self.storage.save_metadata(podcast_id, metadata)
                
            logger.info(f"Podcast {podcast_id} generation completed in {time.time() - start_time:.2f}s")
            
        except Exception as e:
            logger.error(f"Failed to generate podcast {podcast_id}: {e}")
            self.storage.update_status(podcast_id, PodcastStatus.FAILED, str(e))
            
    async def _analyze_request(self, state: PodcastGenerationState) -> PodcastGenerationState:
        """Analyze the user's request to extract key information"""
        logger.info(f"Analyzing request for podcast {state.podcast_id}")
        state.current_step = "analyzing_request"
        
        # For now, we'll pass through - in a full implementation,
        # this would analyze the prompt for tone, style, topics, etc.
        return state
        
    async def _select_characters(self, state: PodcastGenerationState) -> PodcastGenerationState:
        """Select or validate characters for the podcast"""
        logger.info(f"Selecting characters for podcast {state.podcast_id}")
        state.current_step = "selecting_characters"
        
        # Get full character details
        characters = []
        for char_id in state.request.character_ids:
            char = self.character_manager.get_character_by_id(char_id)
            if char:
                characters.append(char.to_dict())
                
        state.characters = characters
        return state
        
    async def _generate_outline(self, state: PodcastGenerationState) -> PodcastGenerationState:
        """Generate podcast outline based on prompt and characters"""
        logger.info(f"Generating outline for podcast {state.podcast_id}")
        state.current_step = "generating_outline"
        
        # Build character context
        character_context = "\n".join([
            f"- {char['name']} ({char['role']}): {char['description']}"
            for char in state.characters
        ])
        
        # Generate outline using LLM
        system_prompt = """You are a podcast script writer. Create a detailed outline for a podcast episode.
The outline should include:
1. Episode title
2. Brief introduction
3. Main topics/segments to cover
4. Key points for each segment
5. Natural transition points

Keep the content appropriate for the requested length and ensure good pacing."""
        
        user_prompt = f"""Create a podcast outline for:
Topic: {state.request.prompt}
Length: {state.request.length_minutes} minutes
Characters:
{character_context}

Return the outline as a JSON object with this structure:
{{
    "title": "Episode Title",
    "introduction": "Brief intro text",
    "segments": [
        {{
            "title": "Segment Title",
            "duration_minutes": 1.5,
            "key_points": ["point 1", "point 2"],
            "main_speaker": "Character Name"
        }}
    ],
    "conclusion": "Brief conclusion text"
}}"""
        
        try:
            outline_json = await self.llm.generate_content_async(
                prompt=user_prompt,
                system_prompt=system_prompt,
                model="gemini-2.0-flash-exp",
                json_mode=True,
                temperature=0.7
            )
            
            state.outline = json.loads(outline_json)
            
            # Update title if generated
            if state.outline.get("title") and not state.request.title:
                metadata = self.storage.load_metadata(state.podcast_id)
                if metadata:
                    metadata.title = state.outline["title"]
                    self.storage.save_metadata(state.podcast_id, metadata)
                    
        except Exception as e:
            logger.error(f"Failed to generate outline: {e}")
            state.error = f"Failed to generate outline: {str(e)}"
            
        return state
        
    async def _write_segments(self, state: PodcastGenerationState) -> PodcastGenerationState:
        """Write detailed dialogue for each segment"""
        logger.info(f"Writing segments for podcast {state.podcast_id}")
        state.current_step = "writing_segments"
        self.storage.update_status(state.podcast_id, PodcastStatus.GENERATING_SCRIPT)
        
        if not state.outline:
            state.error = "No outline available"
            return state
            
        segments = []
        
        # Build character personality context
        char_context = self._build_character_context(state.characters)
        
        for idx, segment in enumerate(state.outline.get("segments", [])):
            logger.info(f"Writing segment {idx + 1}: {segment.get('title', 'Untitled')}")
            
            # Generate dialogue for this segment
            dialogue = await self._generate_segment_dialogue(
                segment=segment,
                characters=state.characters,
                char_context=char_context,
                segment_number=idx + 1,
                total_segments=len(state.outline["segments"]),
                introduction=state.outline.get("introduction", "") if idx == 0 else None,
                conclusion=state.outline.get("conclusion", "") if idx == len(state.outline["segments"]) - 1 else None
            )
            
            segments.append({
                "title": segment["title"],
                "duration_minutes": segment["duration_minutes"],
                "dialogues": dialogue
            })
            
        state.segments = segments
        return state
        
    async def _add_effects(self, state: PodcastGenerationState) -> PodcastGenerationState:
        """Add emotion annotations and sound effects to the script"""
        logger.info(f"Adding effects to podcast {state.podcast_id}")
        state.current_step = "adding_effects"
        
        # For now, we'll create the final transcript structure
        # In a full implementation, this would add emotion tags, pauses, etc.
        
        speakers = [
            {
                "name": char["name"],
                "voice": char.get("voice_name", ""),
                "avatar": char.get("avatar_name", "")
            }
            for char in state.characters
        ]
        
        transcript = {
            "title": state.outline.get("title", "Untitled Podcast") if state.outline else "Untitled Podcast",
            "speakers": speakers,
            "segments": state.segments,
            "metadata": {
                "generated_at": datetime.utcnow().isoformat(),
                "length_minutes": state.request.length_minutes,
                "prompt": state.request.prompt
            }
        }
        
        state.transcript = transcript
        
        # Save transcript
        self.storage.save_transcript(state.podcast_id, transcript)
        
        return state
        
    async def _generate_media(self, state: PodcastGenerationState) -> PodcastGenerationState:
        """Generate audio and video files"""
        logger.info(f"Generating media for podcast {state.podcast_id}")
        state.current_step = "generating_media"
        
        try:
            # Update status
            self.storage.update_status(state.podcast_id, PodcastStatus.GENERATING_AUDIO)
            
            # Initialize TTS engine with config
            tts_config_path = PathManager.resolve_config_path("tts/tts_config.json")
            tts_rules = []
            try:
                with open(tts_config_path, 'r') as f:
                    import json
                    config = json.load(f)
                    tts_rules = config.get('rules', [])
            except Exception as e:
                logger.warning(f"Could not load TTS config: {e}")
                
            tts_engine = TTSEngine(tts_rules=tts_rules)
            
            # Generate audio (this uses the existing TTS engine)
            transcript_path = self.storage.get_podcast_dir(state.podcast_id) / "transcript.json"
            audio_files = tts_engine.generate_audio(state.transcript)
            
            # Update status to generating video
            self.storage.update_status(state.podcast_id, PodcastStatus.GENERATING_VIDEO)
            
            # Initialize video generator
            video_generator = VideoGenerator(
                storage_manager=self.storage,
                tts_engine=tts_engine
            )
            
            # Generate videos
            video_output_dir = video_generator.generate_video_from_transcript(
                transcript=state.transcript,
                transcript_path=transcript_path,
                content_type="podcast"
            )
            
            logger.info(f"Media generation completed for podcast {state.podcast_id}")
            
        except Exception as e:
            logger.error(f"Failed to generate media: {e}")
            state.error = f"Failed to generate media: {str(e)}"
            
        return state
        
    def _build_character_context(self, characters: List[Dict]) -> str:
        """Build detailed character context for dialogue generation"""
        context_parts = []
        
        for char in characters:
            context = f"""
{char['name']} ({char['role']}):
- Personality: {char.get('personality', 'N/A')}
- Speaking style: {char.get('voice_description', 'Natural speaking style')}
- Background: {char.get('backstory', 'N/A')}"""
            
            if char.get('relationships'):
                context += f"\n- Relationships: {char['relationships']}"
                
            context_parts.append(context)
            
        return "\n\n".join(context_parts)
        
    async def _generate_segment_dialogue(
        self, 
        segment: Dict,
        characters: List[Dict],
        char_context: str,
        segment_number: int,
        total_segments: int,
        introduction: Optional[str] = None,
        conclusion: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """Generate dialogue for a single segment"""
        
        system_prompt = f"""You are a professional podcast script writer. Generate natural, engaging dialogue between podcast hosts.

Character Details:
{char_context}

Guidelines:
1. Write natural conversational dialogue with interruptions, reactions, and back-and-forth
2. Include [emotion] tags for voice acting (e.g., [excited], [thoughtful], [laughing])
3. Add [pause] tags for dramatic effect
4. Keep dialogue segments under 150 words each for natural pacing
5. Ensure each character maintains their unique voice and personality
6. Include natural transitions and reactions between speakers"""
        
        # Build the user prompt
        intro_text = f"\nStart with introduction: {introduction}" if introduction else ""
        conclusion_text = f"\nEnd with conclusion: {conclusion}" if conclusion else ""
        
        user_prompt = f"""Generate dialogue for podcast segment {segment_number}/{total_segments}:
Title: {segment['title']}
Duration: {segment['duration_minutes']} minutes
Key Points: {', '.join(segment.get('key_points', []))}
Main Speaker: {segment.get('main_speaker', characters[0]['name'])}
{intro_text}
{conclusion_text}

Generate approximately {int(segment['duration_minutes'] * 150)} words of dialogue.

Return as a JSON array of dialogue objects:
[
    {{
        "speaker": "Character Name",
        "text": "What they say with [emotion] tags"
    }}
]"""
        
        try:
            dialogue_json = await self.llm.generate_content_async(
                prompt=user_prompt,
                system_prompt=system_prompt,
                model="gemini-2.0-flash-exp",
                json_mode=True,
                temperature=0.8,
                max_tokens=2000
            )
            
            return json.loads(dialogue_json)
            
        except Exception as e:
            logger.error(f"Failed to generate dialogue for segment {segment_number}: {e}")
            # Return a fallback dialogue
            return [
                {
                    "speaker": characters[0]['name'],
                    "text": f"[apologetic] We're having some technical difficulties with this segment about {segment['title']}. Let's move on to the next topic."
                }
            ]
            
    def _calculate_duration(self, transcript: Optional[Dict]) -> float:
        """Calculate estimated duration based on word count"""
        if not transcript or not transcript.get("segments"):
            return 0.0
            
        total_words = 0
        for segment in transcript["segments"]:
            for dialogue in segment.get("dialogues", []):
                # Remove emotion tags and count words
                text = dialogue.get("text", "")
                clean_text = text.replace("[pause]", "")
                # Remove emotion tags
                import re
                clean_text = re.sub(r'\[[\w\s]+\]', '', clean_text)
                total_words += len(clean_text.split())
                
        # Estimate ~150 words per minute
        return total_words / 150.0

