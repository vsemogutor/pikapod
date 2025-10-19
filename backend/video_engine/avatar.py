from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
import json
import random

@dataclass
class Avatar:
    name: str
    provider: str
    gender: str = "other"
    type: str = "photo"
    id: List[str] = field(default_factory=list)
    voice_id: Optional[str] = None
    description: str = ""
    tags: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        if not self.provider:
            raise ValueError("Avatar must have a provider")
        
        if not self.id:
            raise ValueError("Avatar must have at least one ID")
        
        # Validate gender
        valid_genders = ['male', 'female', 'other']
        if self.gender not in valid_genders:
            raise ValueError(f"Avatar gender must be one of {valid_genders}, got: {self.gender}")
        
        # Validate type
        valid_types = ['photo', '3d', 'cartoon', 'realistic']
        if self.type not in valid_types:
            raise ValueError(f"Avatar type must be one of {valid_types}, got: {self.type}")
        
        # Ensure tags is a list
        if isinstance(self.tags, str):
            self.tags = [self.tags]

    
    def get_random_id(self) -> str:
        return random.choice(self.id)
    
    def matches_criteria(self,
                        provider: Optional[str] = None,
                        gender: Optional[str] = None,
                        type: Optional[str] = None,
                        tags: Optional[List[str]] = None) -> bool:
        if provider and self.provider != provider:
            return False
        
        if gender and self.gender.lower() != gender.lower():
            return False
        
        if type and self.type != type:
            return False
        
        if tags and not self.has_all_tags(tags):
            return False
        
        return True
    
    @classmethod
    def from_dict(cls, name: str, config: Dict[str, Any]) -> 'Avatar':
        id_value = config['id']
        if not isinstance(id_value, list):
            raise ValueError(f"Avatar ID must be a list, got: {type(id_value)}")
        
        return cls(
            name=name,
            provider=config['provider'],
            gender=config.get('gender', 'other'),
            type=config.get('type', 'photo'),
            id=id_value,
            voice_id=config.get('voice_id'),
            description=config.get('description', ''),
            tags=config.get('tags', [])
        )
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            'provider': self.provider,
            'gender': self.gender,
            'type': self.type,
            'id': self.id,
            'voice_id': self.voice_id,
            'description': self.description,
            'tags': self.tags
        }
            
        return result 