from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
import json
from loguru import logger

from .path_manager import PathManager
# from src.workflows.queue.queue_repository import FileLock  # TODO: Implement or remove if not needed


class ContentGenerationLogger:
    def __init__(self, content_type: str, request_id: str, file_path: Optional[Path] = None):
        self.content_type = content_type
        self.request_id = request_id
        if file_path is None:
            base_dir = PathManager.get_logs_dir() / "content_generation" / content_type
            base_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = base_dir / f"{request_id}_{timestamp}.log"
        else:
            file_path.parent.mkdir(parents=True, exist_ok=True)
        self.file_path = file_path

    @classmethod
    def existing_or_new(cls, content_type: str, request_id: str) -> "ContentGenerationLogger":
        base_dir = PathManager.get_logs_dir() / "content_generation" / content_type
        base_dir.mkdir(parents=True, exist_ok=True)
        existing = sorted(base_dir.glob(f"{request_id}_*.log"))
        if existing:
            return cls(content_type, request_id, existing[-1])
        return cls(content_type, request_id)

    

    def _write(self, text: str) -> None:
        # Simple file writing without lock for now
        # TODO: Implement proper file locking if needed for concurrent access
        try:
            with open(self.file_path, "a", encoding="utf-8") as f:
                f.write(text)
        except Exception:
            logger.error(f"Error writing to {self.file_path}: {text}")
            # Swallow logging errors to avoid impacting the app flow
            pass

    def log_header(self, title: str) -> None:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._write(f"\n=== {title} [{timestamp}] ===\n")

    def log_kv(self, data: Dict[str, Any]) -> None:
        for k, v in data.items():
            try:
                serialized = json.dumps(v, ensure_ascii=False, indent=2) if isinstance(v, (dict, list)) else str(v)
            except Exception:
                serialized = str(v)
            self._write(f"{k}: {serialized}\n")

    def log_text(self, text: str) -> None:
        self._write(text.rstrip() + "\n")

    def log_json(self, label: str, data: Any) -> None:
        try:
            payload = json.dumps(data, ensure_ascii=False, indent=2)
        except Exception:
            payload = str(data)
        self._write(f"{label}:\n{payload}\n")

    def log_step(self, name: str, prompt: Optional[str] = None, response: Optional[str] = None, extra: Optional[Dict[str, Any]] = None) -> None:
        self.log_header(f"Step: {name}")
        if extra:
            self.log_kv(extra)
        if prompt is not None:
            self._write("Prompt:\n")
            self._write((prompt or "").rstrip() + "\n")
        if response is not None:
            self._write("Response:\n")
            self._write((response or "").rstrip() + "\n")


