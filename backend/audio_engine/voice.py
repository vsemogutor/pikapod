from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
import json
from ..config import settings

@dataclass
class Voice:
    name: str
    provider: str
    model: Optional[str] = settings.ELEVENLABS_MODEL
    gender: str = 'other'
    traits: List[str] = field(default_factory=list)
    energy: str = 'moderate'
    provider_ids: Optional[Dict[str, str]] = field(default_factory=dict)
    volume_boost: Optional[float] = None
    
    def __post_init__(self):
        if not self.provider:
            raise ValueError("Voice must have a provider")
        
        # Validate gender
        if self.gender not in ['female', 'male', 'other']:
            raise ValueError(f"Gender must be 'female', 'male', or 'other', got: {self.gender}")
        
        # Validate energy
        if self.energy not in ['high', 'low', 'moderate']:
            raise ValueError(f"Energy must be 'high', 'low', or 'moderate', got: {self.energy}")
        
        # Ensure traits is a list
        if isinstance(self.traits, str):
            self.traits = [self.traits]
        
        # Ensure provider_ids is a dict
        if self.provider_ids is None:
            self.provider_ids = {}
    
    def get_provider_id(self, provider_name: str) -> Optional[str]:
        """Get the voice ID for a specific provider."""
        return self.provider_ids.get(provider_name)
    
    def set_provider_id(self, provider_name: str, provider_id: str) -> None:
        """Set the voice ID for a specific provider."""
        if self.provider_ids is None:
            self.provider_ids = {}
        self.provider_ids[provider_name] = provider_id
    
    def has_provider_id(self, provider_name: str) -> bool:
        """Check if this voice has an ID for the specified provider."""
        return provider_name in (self.provider_ids or {})
    
    def get_default_id(self) -> Optional[str]:
        """Get the first provider ID available, if any."""
        return next(iter(self.provider_ids.values()))
    
    @classmethod
    def from_dict(cls, name: str, config: Dict[str, Any]) -> 'Voice':
        return cls(
            name=name,
            provider=config['provider'],
            model=config.get('model', settings.ELEVENLABS_MODEL),
            gender=config.get('gender', 'other'),
            traits=config.get('traits', []),
            energy=config.get('energy', 'moderate'),
            provider_ids=config.get('provider_ids', {}),
            volume_boost=config.get('volume_boost')
        )
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            'provider': self.provider,
            'model': self.model,
            'gender': self.gender,
            'traits': self.traits,
            'energy': self.energy
        }
        
        if self.provider_ids:
            result['provider_ids'] = self.provider_ids
        if self.volume_boost is not None:
            result['volume_boost'] = self.volume_boost
            
        return result
    
    def has_trait(self, trait: str) -> bool:
        return trait in self.traits
    
    def has_any_trait(self, traits: List[str]) -> bool:
        return bool(set(traits) & set(self.traits))
    
    def has_all_traits(self, traits: List[str]) -> bool:
        return set(traits).issubset(set(self.traits))
    
    def matches_criteria(self,
                        provider: Optional[str] = None,
                        gender: Optional[str] = None,
                        traits: Optional[List[str]] = None,
                        energy: Optional[str] = None) -> bool:
        if provider and self.provider != provider:
            return False
        
        if gender and self.gender != gender:
            return False
        
        if traits and not self.has_all_traits(traits):
            return False
        
        if energy and self.energy != energy:
            return False
        
        return True
    
    def __str__(self) -> str:
        return f"Voice(name='{self.name}', provider='{self.provider}', gender={self.gender}, traits={self.traits})"
    
    def __repr__(self) -> str:
        return self.__str__() 