#!/usr/bin/env python
"""
Startup script for Pikapod backend server
"""
import uvicorn
import sys
from pathlib import Path

# Add project root to path before importing anything
backend_path = Path(__file__).parent
project_root = backend_path.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.main import app
from backend.core.config import settings

if __name__ == "__main__":
    print(f"Starting Pikapod API server on {settings.HOST}:{settings.PORT}")
    print(f"Documentation available at http://{settings.HOST}:{settings.PORT}/docs")
    
    uvicorn.run(
        app,
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
