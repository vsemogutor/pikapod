# Pikapod Backend

FastAPI-based backend for the Pikapod video podcast creation tool.

## Features

- **Podcast Generation**: AI-powered script generation using LangGraph
- **Character Management**: Pre-configured podcast hosts with personalities
- **Media Generation**: Audio (TTS) and video (HeyGen) generation
- **Call-In Feature**: WebSocket-based integration with ElevenLabs conversational avatars
- **File-Based Storage**: No database required, all data stored as JSON files

## Setup

1. **Install Dependencies**:
```bash
pip install -r requirements.txt
```

2. **Environment Variables**:
Create a `.env` file in the backend directory:
```env
# API Keys (inherit from parent config if available)
GEMINI_API_KEY=your_key_here
ELEVENLABS_API_KEY=your_key_here
HEYGEN_API_KEY=your_key_here

# Server Settings
HOST=0.0.0.0
PORT=8000
DEBUG=true

# Storage
OUTPUT_DIR=../output
TEMP_DIR=../output/temp
```

3. **Run the Server**:
```bash
python main.py
```

Or with auto-reload:
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## API Documentation

Once running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Architecture

```
backend/
├── api/              # API endpoints
├── core/             # Core configuration
├── models/           # Pydantic models
└── services/         # Business logic
    ├── storage_manager.py      # File-based storage
    ├── podcast_generator.py    # LangGraph workflow
    └── callin_manager.py       # WebSocket handling
```

## Key Endpoints

### Podcasts
- `POST /api/podcasts/generate` - Generate a new podcast
- `GET /api/podcasts` - List all podcasts
- `GET /api/podcasts/{id}` - Get podcast details
- `GET /api/podcasts/{id}/status` - Check generation status

### Characters
- `GET /api/characters` - List available characters
- `GET /api/characters/{id}` - Get character details

### Call-In
- `POST /api/callin/start` - Start a call-in session
- `WS /api/callin/ws/{session_id}` - WebSocket for real-time communication

## Development

The backend integrates with existing modules from the parent `src` directory:
- `audio_engine` - TTS generation
- `video_engine` - HeyGen video generation
- `characters` - Character management
- `llm_provider` - LLM abstraction

## Storage Structure

```
output/
└── podcasts/
    └── {podcast_id}/
        ├── metadata.json      # Podcast metadata
        ├── transcript.json    # Generated script
        ├── videos/           # Generated videos
        │   └── playlist.json
        └── audio/            # Generated audio
```
