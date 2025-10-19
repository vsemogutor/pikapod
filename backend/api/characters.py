from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
import sys
from pathlib import Path

# Add parent backend to path to access existing modules
parent_path = Path(__file__).parent.parent
if str(parent_path) not in sys.path:
    sys.path.insert(0, str(parent_path))

from backend.characters import CharacterManager, Character
from backend.models.podcast import CharacterInfo

router = APIRouter()

def get_character_manager() -> CharacterManager:
    """Get character manager instance"""
    return CharacterManager()

@router.get("/", response_model=List[CharacterInfo])
async def list_characters(
    tag: Optional[str] = None,
    character_manager: CharacterManager = Depends(get_character_manager)
):
    """List all available podcast characters"""
    try:
        if tag:
            characters = character_manager.get_character_by_tag(tag)
        else:
            characters = character_manager.characters
        
        # Filter only enabled characters
        enabled_characters = [c for c in characters if c.enabled]
        
        # Convert to API response format
        return [
            CharacterInfo(
                id=char.id,
                name=char.name,
                role=char.role,
                description=char.description,
                avatar_id=char.avatar_name,
                voice_id=char.voice_name
            )
            for char in enabled_characters
        ]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{character_id}", response_model=CharacterInfo)
async def get_character(
    character_id: str,
    character_manager: CharacterManager = Depends(get_character_manager)
):
    """Get details for a specific character"""
    character = character_manager.get_character_by_id(character_id)
    
    if not character or not character.enabled:
        raise HTTPException(status_code=404, detail="Character not found")
    
    return CharacterInfo(
        id=character.id,
        name=character.name,
        role=character.role,
        description=character.description,
        avatar_id=character.avatar_name,
        voice_id=character.voice_name
    )

@router.get("/{character_id}/full")
async def get_character_full_details(
    character_id: str,
    character_manager: CharacterManager = Depends(get_character_manager)
):
    """Get full details for a character including personality and backstory"""
    character = character_manager.get_character_by_id(character_id)
    
    if not character or not character.enabled:
        raise HTTPException(status_code=404, detail="Character not found")
    
    return character.to_dict()

@router.get("/tags/list")
async def list_character_tags(
    character_manager: CharacterManager = Depends(get_character_manager)
):
    """List all available character tags"""
    try:
        all_tags = set()
        for character in character_manager.characters:
            if character.enabled:
                all_tags.update(character.tags)
        
        return sorted(list(all_tags))
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
