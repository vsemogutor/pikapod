import { useState, useRef, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation } from '@tanstack/react-query'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Play, Pause, Phone, PhoneOff, Loader2, 
  ChevronLeft, Volume2, Users 
} from 'lucide-react'
import { podcastsApi, callInApi } from '@/services/api'
import CallInModal from '@/components/CallInModal'
import VideoPlayer from '@/components/VideoPlayer'

export default function PodcastPlayer() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [isPlaying, setIsPlaying] = useState(false)
  const [currentSegment, setCurrentSegment] = useState(0)
  const [showCallIn, setShowCallIn] = useState(false)
  const [callInSession, setCallInSession] = useState<string | null>(null)
  const videoRef = useRef<HTMLVideoElement>(null)

  // Fetch podcast details
  const { data: podcast, isLoading, error } = useQuery({
    queryKey: ['podcast', id],
    queryFn: async () => {
      const response = await podcastsApi.get(id!)
      return response.data
    },
    refetchInterval: (data) => {
      // Poll while generating
      if (data?.metadata?.status === 'completed' || data?.metadata?.status === 'failed') {
        return false
      }
      return 5000 // Poll every 5 seconds
    },
  })

  // Start call-in session
  const startCallIn = useMutation({
    mutationFn: async (characterId: string) => {
      const response = await callInApi.start({
        podcast_id: id!,
        character_id: characterId,
        user_name: 'Listener',
      })
      return response.data
    },
    onSuccess: (data) => {
      setCallInSession(data.session_id)
      if (videoRef.current) {
        videoRef.current.pause()
      }
      setIsPlaying(false)
    },
  })

  // End call-in session
  const endCallIn = useMutation({
    mutationFn: (sessionId: string) => callInApi.end(sessionId),
    onSuccess: () => {
      setCallInSession(null)
      setShowCallIn(false)
    },
  })

  const handleCallIn = () => {
    setShowCallIn(true)
  }

  const handleCallInEnd = () => {
    if (callInSession) {
      endCallIn.mutate(callInSession)
    }
  }

  const handlePlayPause = () => {
    if (videoRef.current) {
      if (isPlaying) {
        videoRef.current.pause()
      } else {
        videoRef.current.play()
      }
      setIsPlaying(!isPlaying)
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="h-8 w-8 animate-spin text-primary-600" />
      </div>
    )
  }

  if (error || !podcast) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600 mb-4">Failed to load podcast</p>
        <button onClick={() => navigate('/library')} className="btn-secondary">
          Back to Library
        </button>
      </div>
    )
  }

  const isGenerating = podcast.metadata.status !== 'completed' && podcast.metadata.status !== 'failed'
  const segments = podcast.segments || []
  const playlist = podcast.playlist

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="mb-6">
        <button
          onClick={() => navigate('/library')}
          className="inline-flex items-center text-gray-600 hover:text-gray-900 mb-4"
        >
          <ChevronLeft className="h-4 w-4 mr-1" />
          Back to Library
        </button>
        
        <h1 className="text-3xl font-bold text-gray-900 mb-2">
          {podcast.metadata.title}
        </h1>
        
        <div className="flex items-center space-x-4 text-sm text-gray-600">
          <span className="flex items-center">
            <Users className="h-4 w-4 mr-1" />
            {podcast.metadata.characters.map(c => c.name).join(', ')}
          </span>
          <span>{podcast.metadata.length_minutes} minutes</span>
        </div>
      </div>

      {isGenerating ? (
        <div className="card p-12 text-center">
          <Loader2 className="h-12 w-12 animate-spin text-primary-600 mx-auto mb-4" />
          <h2 className="text-xl font-semibold mb-2">Generating Your Podcast</h2>
          <p className="text-gray-600">
            Status: {podcast.metadata.status.replace(/_/g, ' ')}
          </p>
          <p className="text-sm text-gray-500 mt-4">
            This may take a few minutes. Feel free to leave and come back!
          </p>
        </div>
      ) : podcast.metadata.status === 'failed' ? (
        <div className="card p-12 text-center">
          <p className="text-red-600 mb-4">
            Failed to generate podcast: {podcast.metadata.error}
          </p>
          <button onClick={() => navigate('/create')} className="btn-primary">
            Try Again
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Video Player */}
          <div className="lg:col-span-2">
            <div className="card overflow-hidden">
              {playlist?.files?.[currentSegment] && (
                <VideoPlayer
                  ref={videoRef}
                  src={`/static/podcasts/${id}/videos/${playlist.files[currentSegment].file}`}
                  poster="/podcast-thumbnail.jpg"
                  onPlay={() => setIsPlaying(true)}
                  onPause={() => setIsPlaying(false)}
                  onEnded={() => {
                    if (currentSegment < playlist.files.length - 1) {
                      setCurrentSegment(currentSegment + 1)
                    } else {
                      setIsPlaying(false)
                    }
                  }}
                />
              )}
              
              {/* Player Controls */}
              <div className="p-4 bg-gray-50">
                <div className="flex items-center justify-between">
                  <button
                    onClick={handlePlayPause}
                    className="btn-primary rounded-full p-3"
                  >
                    {isPlaying ? (
                      <Pause className="h-5 w-5" />
                    ) : (
                      <Play className="h-5 w-5" />
                    )}
                  </button>
                  
                  <div className="flex items-center space-x-2">
                    <Volume2 className="h-5 w-5 text-gray-600" />
                    <motion.button
                      onClick={handleCallIn}
                      className="btn-secondary flex items-center"
                      whileHover={{ scale: 1.05 }}
                      whileTap={{ scale: 0.95 }}
                    >
                      <Phone className="h-4 w-4 mr-2" />
                      Call In
                    </motion.button>
                  </div>
                </div>
              </div>
            </div>

            {/* Segment List */}
            {segments.length > 1 && (
              <div className="mt-6">
                <h3 className="text-lg font-semibold mb-3">Segments</h3>
                <div className="space-y-2">
                  {segments.map((segment, index) => (
                    <button
                      key={index}
                      onClick={() => setCurrentSegment(index)}
                      className={`w-full text-left p-3 rounded-lg transition-colors ${
                        currentSegment === index
                          ? 'bg-primary-100 text-primary-900'
                          : 'bg-white hover:bg-gray-50'
                      }`}
                    >
                      <div className="font-medium">{segment.title}</div>
                      <div className="text-sm text-gray-600">
                        {segment.duration_minutes} min
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Transcript */}
          <div className="lg:col-span-1">
            <div className="card p-6 max-h-[600px] overflow-y-auto">
              <h3 className="text-lg font-semibold mb-4">Transcript</h3>
              {segments[currentSegment]?.dialogues?.map((dialogue, index) => (
                <div key={index} className="mb-4">
                  <div className="font-medium text-sm text-gray-700">
                    {dialogue.speaker}
                  </div>
                  <div className="text-gray-600 text-sm mt-1">
                    {dialogue.text}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Call-In Modal */}
      <AnimatePresence>
        {showCallIn && (
          <CallInModal
            characters={podcast.metadata.characters}
            onSelectCharacter={(characterId) => {
              startCallIn.mutate(characterId)
            }}
            onClose={() => setShowCallIn(false)}
            isLoading={startCallIn.isPending}
            sessionId={callInSession}
            onEndCall={handleCallInEnd}
          />
        )}
      </AnimatePresence>
    </div>
  )
}
