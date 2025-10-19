from enum import Enum
from dataclasses import dataclass
from typing import Dict, Optional, List, Any

class ProviderType(Enum):
    GOOGLE = "google" 
    PERPLEXITY = "perplexity"

@dataclass
class GenerationRequest:
    prompt: str
    system_prompt: Optional[str] = None
    model_spec: Optional[str] = None
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    json_mode: bool = False
    allow_truncate_message: bool = False
    tools: Optional[List[Dict[str, Any]]] = None 