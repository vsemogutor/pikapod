from pathlib import Path
from typing import Optional
import os
from loguru import logger


class PathManager:
    
    _project_root: Optional[Path] = None
    _output_dir: Optional[Path] = None
    
    @classmethod
    def _find_project_root(cls) -> Path:
        if cls._project_root is not None:
            return cls._project_root
            
        current = Path(__file__).resolve()
        
        # Walk up the directory tree looking for project root indicators
        while current.parent != current:  # Stop at filesystem root
            # Check for project root indicators
            # Look for backend and config directories which are at the project root
            if (current / "backend").exists() and (current / "config").exists():
                logger.info(f"Found project root: {current}")
                cls._project_root = current
                return current
            current = current.parent
        
        # Fallback: use current working directory
        fallback = Path.cwd()
        logger.warning(f"Could not find project root, using CWD: {fallback}")
        cls._project_root = fallback
        return fallback
    
    @classmethod
    def _resolve_output_dir(cls) -> Path:
        if cls._output_dir is not None:
            return cls._output_dir
            
        env_output_dir = os.getenv('OUTPUT_DIR')
        if env_output_dir:
            cls._output_dir = Path(env_output_dir).resolve()
            logger.info(f"Using OUTPUT_DIR from environment: {cls._output_dir}")
        else:
            # Use project root + output
            project_root = cls._find_project_root()
            cls._output_dir = (project_root / "output").resolve()
            logger.info(f"Using default output directory: {cls._output_dir}")
        
        return cls._output_dir
    
    @classmethod
    def get_output_dir(cls) -> Path:
        return cls._resolve_output_dir()
    
    @classmethod
    def resolve_path(cls, relative_path: str) -> Path:
        project_root = cls._find_project_root()
        return (project_root / relative_path).resolve()
    
    @classmethod
    def resolve_output_path(cls, relative_path: str) -> Path:
        output_dir = cls._resolve_output_dir()
        return (output_dir / relative_path).resolve()

    @classmethod
    def resolve_temp_path(cls, relative_path: str) -> Path:
        temp_dir = cls.get_temp_dir()
        return (temp_dir / relative_path).resolve()

    @classmethod
    def resolve_config_path(cls, relative_path: str) -> Path:
        config_dir = cls.get_config_dir()
        return (config_dir / relative_path).resolve()

    @classmethod
    def resolve_data_path(cls, relative_path: str) -> Path:
        data_dir = cls.get_data_dir()
        return (data_dir / relative_path).resolve()

    @classmethod
    def get_project_root(cls) -> Path:
        return cls._find_project_root()
    
    @classmethod
    def get_config_dir(cls) -> Path:
        return cls.resolve_path("config")
    
    @classmethod
    def get_assets_dir(cls) -> Path:
        return cls.resolve_path("backend/assets")
    
    @classmethod
    def get_data_dir(cls) -> Path:
        return cls.resolve_path("data")
    
    @classmethod
    def get_logs_dir(cls) -> Path:
        return cls.resolve_path("logs")
    
    @classmethod
    def get_tokens_dir(cls) -> Path:
        return cls.resolve_path("tokens")
    
    @classmethod
    def get_downloads_dir(cls) -> Path:
        return cls.resolve_path("downloads")

    @classmethod
    def get_temp_dir(cls) -> Path:
        return cls.resolve_path("data/temp")