import axios from 'axios'

export const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
})

// Types
export interface Character {
  id: string
  name: string
  role: string
  description: string
  avatar_id?: string
  voice_id?: string
}

export interface PodcastRequest {
  prompt: string
  character_ids: string[]
  length_minutes: number
  title?: string
}

export interface PodcastResponse {
  id: string
  title: string
  status: 'pending' | 'generating_script' | 'generating_audio' | 'generating_video' | 'completed' | 'failed'
  characters: Character[]
  created_at: string
  video_urls?: string[]
  audio_url?: string
  transcript_url?: string
  playlist_url?: string
  error?: string
}

export interface PodcastListResponse {
  podcasts: PodcastResponse[]
  total: number
  page: number
  page_size: number
}

export interface CallInStartRequest {
  podcast_id: string
  character_id: string
  user_name?: string
}

export interface CallInStartResponse {
  session_id: string
  websocket_url: string
  character_info: any
}

// API methods
export const podcastsApi = {
  generate: (data: PodcastRequest) => 
    api.post<PodcastResponse>('/podcasts/generate', data),
  
  list: (page = 1, pageSize = 20) => 
    api.get<PodcastListResponse>('/podcasts', { params: { page, page_size: pageSize } }),
  
  get: (id: string) => 
    api.get<any>(`/podcasts/${id}`),
  
  getStatus: (id: string) => 
    api.get<{ id: string; status: string; error?: string }>(`/podcasts/${id}/status`),
  
  delete: (id: string) => 
    api.delete(`/podcasts/${id}`),
}

export const charactersApi = {
  list: (tag?: string) => 
    api.get<Character[]>('/characters', { params: tag ? { tag } : {} }),
  
  get: (id: string) => 
    api.get<Character>(`/characters/${id}`),
  
  getTags: () => 
    api.get<string[]>('/characters/tags/list'),
}

export const callInApi = {
  start: (data: CallInStartRequest) => 
    api.post<CallInStartResponse>('/callin/start', data),
  
  end: (sessionId: string) => 
    api.post(`/callin/${sessionId}/end`),
}
