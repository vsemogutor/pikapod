# ElevenLabs Conversational AI Setup

This guide explains how to set up ElevenLabs conversational agents for the Pikapod call-in feature.

## Prerequisites

1. **ElevenLabs API Key**: Get one from [ElevenLabs](https://elevenlabs.io)
2. **Professional or Enterprise Plan**: Required for Conversational AI access
3. **Voice IDs**: Either use existing voices or clone voices for your characters

## Automatic Agent Creation

When you start the Pikapod backend, it automatically:

1. Checks for existing agent configurations
2. Creates conversational agents for each enabled character
3. Saves agent IDs for future use

The agents are stored in `data/elevenlabs_agents.json`.

## Agent Configuration

Each agent is configured with:

- **Character Personality**: Full character profile from `config/characters.json`
- **Voice**: Character's assigned voice or default based on gender
- **Conversation Mode**: Turn-based with 10-second timeout
- **Language**: English (can be changed in code)
- **LLM**: ElevenLabs Turbo v2 (built-in conversational model)

## Voice Setup

### Using Existing Voices

The system maps character voices from `config/voices_config.json`:

```json
{
  "name": "Maya Chen",
  "voice_name": "Juniper",
  // ...
}
```

### Default Voices

If no voice is configured:
- Female characters: Rachel (21m00Tcm4TlvDq8ikWAM)
- Male characters: Adam (pNInz6obpgDQGcFmaJgB)

### Custom Voice Cloning

To clone a voice for a character:

1. Upload voice samples to ElevenLabs
2. Get the voice ID
3. Update `config/voices_config.json`:

```json
{
  "voices": {
    "CharacterVoice": {
      "gender": "female",
      "provider_ids": {
        "elevenlabs": "your-cloned-voice-id"
      }
    }
  }
}
```

## Manual Agent Management

### List All Agents

```python
from backend.services.elevenlabs_agent_manager import ElevenLabsAgentManager

manager = ElevenLabsAgentManager()
await manager.initialize()
print(manager.agents)  # Shows character_id -> agent_id mapping
```

### Update an Agent

```python
# Update agent after character changes
await manager.update_agent("Maya_Chen")
```

### Create Agent for New Character

```python
# Agents are created automatically for new characters
# Just add the character to characters.json and restart
```

## Testing the Call-In Feature

1. **Start Backend**: Agents are created automatically
2. **Open Frontend**: Navigate to a podcast
3. **Click "Call In"**: Select a character
4. **Grant Microphone Access**: Required for conversation
5. **Start Talking**: The agent will respond naturally

## Troubleshooting

### No Agents Created

- Check ElevenLabs API key in `.env`
- Verify you have Conversational AI access
- Check logs for errors during startup

### Voice Not Working

- Ensure voice ID exists in ElevenLabs
- Check voice configuration in `voices_config.json`
- Verify character has `enabled: true`

### Connection Issues

- Check WebSocket connectivity
- Verify agent was created successfully
- Look for errors in browser console

### Audio Quality

- Use a good microphone
- Ensure stable internet connection
- Check browser supports WebRTC

## Cost Optimization

- Agents are created once and reused
- Audio is streamed efficiently
- Only active calls consume credits
- Turn-based mode reduces usage

## Security

- Agents use public auth mode (no user auth required)
- WebSocket URLs are signed and time-limited
- Sessions are properly cleaned up

## LLM Configuration

ElevenLabs Conversational AI supports several LLM models:
- OpenAI models: `gpt-4o-mini`, `gpt-4o`, `gpt-4`, `gpt-3.5-turbo`
- Gemini models: `gemini-2.5-flash`, `gemini-1.5-flash`, `gemini-1.5-pro`
- Claude models: `claude-3-5-sonnet`, `claude-3-haiku`
- Other models: `grok-beta`, various Qwen models, etc.

We use `gemini-2.5-flash` by default since the Gemini API key is already configured for podcast generation. To change the LLM model, edit `conversation_llm` in `elevenlabs_agent_manager.py`:

```python
self.conversation_llm = "gemini-2.5-flash"  # Change this to your preferred model
```

**Note**: ElevenLabs conversational agents use external LLM providers. Both the podcast script generation and real-time conversations can use the same Gemini API key.

## Advanced Configuration

To customize agent behavior, edit `_build_agent_prompt()` in `elevenlabs_agent_manager.py`:

```python
def _build_agent_prompt(self, character: Character) -> str:
    # Customize personality, speaking style, knowledge base, etc.
    prompt = f"Your custom prompt for {character.name}..."
    return prompt
```
