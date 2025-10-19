# Pikapod Frontend

A modern React application for creating and playing AI-generated video podcasts.

## Features

- **Podcast Creation**: Intuitive interface for creating custom AI podcasts
- **Character Selection**: Choose from pre-configured podcast hosts with unique personalities
- **Podcast Library**: View and manage all generated podcasts
- **Video Player**: Watch generated video podcasts with synchronized transcripts
- **Call-In Feature**: Interactive real-time conversation with podcast hosts

## Tech Stack

- **React 18** with TypeScript
- **Vite** for fast development and building
- **Tailwind CSS** for styling
- **React Query** for server state management
- **React Router** for navigation
- **Framer Motion** for animations
- **Radix UI** for accessible components
- **Axios** for API calls

## Setup

1. **Install dependencies:**
```bash
npm install
```

2. **Start development server:**
```bash
npm run dev
```

The app will be available at http://localhost:3000

3. **Build for production:**
```bash
npm run build
```

## Project Structure

```
src/
├── components/       # Reusable UI components
├── pages/           # Page components
├── services/        # API service layer
├── App.tsx          # Main app component
├── main.tsx         # Entry point
└── index.css        # Global styles
```

## Key Components

### Pages

- **CreatePodcast**: Form for creating new podcasts with character selection
- **PodcastLibrary**: Grid view of all generated podcasts
- **PodcastPlayer**: Video player with transcript and call-in functionality

### Components

- **CharacterSelector**: Multi-select character picker
- **VideoPlayer**: Custom video player wrapper
- **CallInModal**: WebSocket-based call interface
- **Toast**: Notification system
- **Layout**: App shell with navigation

## API Integration

The frontend connects to the FastAPI backend on port 8000. API calls are proxied through Vite during development.

## Environment Variables

Create a `.env` file for any frontend-specific configuration:

```env
VITE_API_URL=http://localhost:8000
```

## Call-In Feature

The call-in feature uses WebSockets to establish real-time communication with ElevenLabs conversational avatars. When users "call in":

1. Video playback pauses
2. WebSocket connection establishes
3. Ringing animation plays
4. Two-way audio communication begins
5. Users can talk with the selected podcast host

## Styling

The app uses Tailwind CSS with custom theme colors:
- Primary: Blue shades for main actions
- Secondary: Purple shades for accents
- Custom animations for smooth transitions

## Development

```bash
# Run development server
npm run dev

# Type checking
npm run build

# Linting
npm run lint
```
