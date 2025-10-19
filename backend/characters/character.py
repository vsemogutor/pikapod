from typing import Dict, List
from dataclasses import dataclass, asdict, field

@dataclass
class Character:
    id: str = ""
    name: str = ""
    description: str = ""
    personality: str = ""
    role: str = ""
    gender: str = ""
    species: str = ""
    backstory: str = ""
    relationships: str = ""
    tags: List[str] = field(default_factory=list)
    enabled: bool = True
    category: str = ""
    voice_name: str = ""
    avatar_name: str = ""
    voice_description: str = ""
    deleted: bool = False
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'Character':
        return cls(
            id=data.get('id', ''),
            name=data.get('name', ''),
            description=data.get('description', ''),
            personality=data.get('personality', ''),
            role=data.get('role', ''),
            gender=data.get('gender', ''),
            species=data.get('species', ''),
            backstory=data.get('backstory', ''),
            relationships=data.get('relationships', ''),
            tags=data.get('tags', []),
            enabled=data.get('enabled', True),
            category=data.get('category', ''),
            voice_name=data.get('voice_name', ''),
            avatar_name=data.get('avatar_name', ''),
            voice_description=data.get('voice_description', ""),
            deleted=data.get('deleted', False)
        )
    
    def to_dict(self) -> Dict:
        return asdict(self)