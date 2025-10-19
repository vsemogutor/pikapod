import json
import os
import random
from typing import Dict, List, Optional
from pathlib import Path

from .character import Character

class CharacterManager:
    def __init__(self, characters_file: str = None):
        if characters_file is None:
            # Get the project root directory (parent of backend)
            backend_dir = Path(__file__).parent.parent
            project_root = backend_dir.parent
            characters_file = str(project_root / "config" / "characters.json")
        self.characters_file = characters_file
        self.characters = self._load_characters()

    def _load_characters(self) -> List[Character]:
        if not os.path.exists(self.characters_file):
            return []
        
        with open(self.characters_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            characters_data = data.get('characters', [])
            
            # Convert dictionaries to Character objects and filter enabled ones
            characters = [
                Character.from_dict(char_data) 
                for char_data in characters_data 
            ]
            
            return characters

    def get_character_by_name(self, name: str) -> Optional[Character]:
        for character in self.characters:
            if character.name.lower() == name.lower():
                return character
        return None

    def get_character_by_id(self, id: str) -> Optional[Character]:
        for character in self.characters:
            if character.id.lower() == id.lower():
                return character
        return None

    def get_character_by_tag(self, tag: str) -> List[Character]:
        matching_characters = []
        for character in self.characters:
            if not character.deleted and any(tag.lower() in t.lower() for t in character.tags):
                matching_characters.append(character)
        return matching_characters

    def add_character(self, character: Character) -> None:
        # Check if character with same name already exists
        existing = self.get_character_by_name(character.name)
        if existing and not existing.deleted:
            raise ValueError(f"Character with name '{character.name}' already exists")
        
        # If deleted character exists, update it instead of adding new one
        if existing and existing.deleted:
            existing.description = character.description
            existing.personality = character.personality
            existing.role = character.role
            existing.gender = character.gender
            existing.species = character.species
            existing.backstory = character.backstory
            existing.relationships = character.relationships
            existing.tags = character.tags
            existing.enabled = character.enabled
            existing.category = character.category
            existing.voice_name = character.voice_name
            existing.avatar_name = character.avatar_name
            existing.voice_description = character.voice_description
            existing.deleted = False
        else:
            self.characters.append(character)
        
        self._save_characters()

    def update_character(self, name: str, updates: Dict) -> bool:
        character = self.get_character_by_name(name)
        if not character:
            return False
        
        # Update fields
        for field, value in updates.items():
            if hasattr(character, field) and field != 'name':  # Don't allow name changes
                setattr(character, field, value)
        
        self._save_characters()
        return True

    def delete_character(self, name: str) -> bool:
        character = self.get_character_by_name(name)
        if not character:
            return False
        
        character.deleted = True
        self._save_characters()
        return True

    def _save_characters(self) -> None:
        os.makedirs(os.path.dirname(self.characters_file), exist_ok=True)
        characters_data = [char.to_dict() for char in self.characters]
        with open(self.characters_file, 'w', encoding='utf-8') as f:
            json.dump({'characters': characters_data}, f, indent=2)

    def get_all_characters(self, category: str = '', include_disabled: bool = False, include_deleted: bool = False) -> List[Character]:
        filtered_characters = []
        
        for char in self.characters:
            if char.deleted and not include_deleted:
                continue
            if not char.enabled and not include_disabled:
                continue
            if category and char.category.lower() != category.lower():
                continue
                
            filtered_characters.append(char)
        
        return filtered_characters  

    def get_characters_description_for_prompt(self, category: str = '') -> List[Dict]:
        characters = self.get_all_characters(category)
        random.shuffle(characters)
        character_descriptions = []
        
        for char in characters:
            character_descriptions.append(
                {
                    'name': char.name,
                    'description': char.description,
                    'personality': char.personality,
                    'gender': char.gender,
                    'species': char.species,
                    'backstory': char.backstory,
                    'relationships': char.relationships,
                    'tags': char.tags
                }
            )
            
        return character_descriptions

    def get_charaters_description_for_prompt(self, category: str = '') -> List[Dict]:
        return self.get_characters_description_for_prompt(category)

        
    