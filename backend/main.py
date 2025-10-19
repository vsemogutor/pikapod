from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import uvicorn
from pathlib import Path

from backend.api import podcasts, characters, callin
from backend.core.config import settings
from backend.core.dependencies import get_storage_manager
from backend.services.storage_manager import StorageManager

# Initialize services on startup
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    storage = get_storage_manager()
    storage.initialize()
    
    # Initialize CallInManager to create ElevenLabs agents
    from backend.core.dependencies import get_callin_manager
    callin = get_callin_manager()
    await callin.initialize()
    
    yield
    # Shutdown
    pass

# Create FastAPI app
app = FastAPI(
    title="Pikapod API",
    description="Video podcast creation tool with AI-powered script generation",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(podcasts.router, prefix="/api/podcasts", tags=["podcasts"])
app.include_router(characters.router, prefix="/api/characters", tags=["characters"])
app.include_router(callin.router, prefix="/api/callin", tags=["callin"])

# Mount static files for serving generated content
static_path = Path(settings.OUTPUT_DIR)
if static_path.exists():
    app.mount("/static", StaticFiles(directory=str(static_path)), name="static")

@app.get("/")
async def root():
    return {
        "message": "Welcome to Pikapod API",
        "docs": "/docs",
        "redoc": "/redoc"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
