import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { Phone, PhoneOff, Mic, MicOff, X, Loader2 } from 'lucide-react'
import { Character } from '@/services/api'

interface CallInModalProps {
  characters: Character[]
  onSelectCharacter: (characterId: string) => void
  onClose: () => void
  isLoading: boolean
  sessionId: string | null
  onEndCall: () => void
}

export default function CallInModal({
  characters,
  onSelectCharacter,
  onClose,
  isLoading,
  sessionId,
  onEndCall,
}: CallInModalProps) {
  const [selectedCharacter, setSelectedCharacter] = useState<string | null>(null)
  const [isConnected, setIsConnected] = useState(false)
  const [isMuted, setIsMuted] = useState(false)
  const [isRinging, setIsRinging] = useState(false)
  const [transcript, setTranscript] = useState<{text: string, isUser: boolean}[]>([])
  const wsRef = useRef<WebSocket | null>(null)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const mediaStreamRef = useRef<MediaStream | null>(null)
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const audioContextRef = useRef<AudioContext | null>(null)
  const audioQueueRef = useRef<string[]>([])
  const isPlayingRef = useRef(false)

  useEffect(() => {
    if (sessionId) {
      // Play ringing sound
      setIsRinging(true)
      playRingingSound()
      
      // Connect to WebSocket
      const ws = new WebSocket(`ws://localhost:8000/api/callin/ws/${sessionId}`)
      wsRef.current = ws

      ws.onopen = () => {
        console.log('WebSocket connected')
      }

      ws.onmessage = async (event) => {
        const data = JSON.parse(event.data)
        
        if (data.type === 'status' && data.message === 'connected') {
          setIsRinging(false)
          setIsConnected(true)
          // Start capturing audio
          await startAudioCapture()
        } else if (data.type === 'audio_response') {
          // Queue audio for playback
          audioQueueRef.current.push(data.audio)
          if (!isPlayingRef.current) {
            playNextAudio()
          }
        } else if (data.type === 'transcript') {
          // Add transcript
          setTranscript(prev => [...prev, { text: data.text, isUser: data.is_user }])
        }
      }

      ws.onerror = (error) => {
        console.error('WebSocket error:', error)
      }

      ws.onclose = () => {
        console.log('WebSocket disconnected')
        setIsConnected(false)
      }
    }

    return () => {
      // Cleanup on unmount
      if (wsRef.current) {
        wsRef.current.close()
      }
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
        mediaRecorderRef.current.stop()
      }
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach(track => track.stop())
      }
      if (audioContextRef.current) {
        audioContextRef.current.close()
      }
    }
  }, [sessionId])

  const playRingingSound = async () => {
    // Create a simple ringing sound using Web Audio API
    if (!audioContextRef.current) {
      audioContextRef.current = new AudioContext()
    }
    const ctx = audioContextRef.current
    const oscillator = ctx.createOscillator()
    const gainNode = ctx.createGain()
    
    oscillator.connect(gainNode)
    gainNode.connect(ctx.destination)
    
    oscillator.frequency.value = 440 // A4 note
    gainNode.gain.setValueAtTime(0.3, ctx.currentTime)
    gainNode.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.5)
    
    oscillator.start(ctx.currentTime)
    oscillator.stop(ctx.currentTime + 0.5)
  }

  const playNextAudio = async () => {
    if (audioQueueRef.current.length === 0) {
      isPlayingRef.current = false
      return
    }
    
    isPlayingRef.current = true
    const audioBase64 = audioQueueRef.current.shift()!
    
    try {
      // Convert base64 to blob
      const audioData = atob(audioBase64)
      const arrayBuffer = new ArrayBuffer(audioData.length)
      const view = new Uint8Array(arrayBuffer)
      for (let i = 0; i < audioData.length; i++) {
        view[i] = audioData.charCodeAt(i)
      }
      
      const blob = new Blob([arrayBuffer], { type: 'audio/mpeg' })
      const audioUrl = URL.createObjectURL(blob)
      
      // Play audio
      const audio = new Audio(audioUrl)
      audio.onended = () => {
        URL.revokeObjectURL(audioUrl)
        playNextAudio()
      }
      await audio.play()
    } catch (error) {
      console.error('Error playing audio:', error)
      isPlayingRef.current = false
    }
  }

  const startAudioCapture = async () => {
    try {
      // Get microphone access
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      mediaStreamRef.current = stream
      
      // Create MediaRecorder
      const mediaRecorder = new MediaRecorder(stream, {
        mimeType: 'audio/webm;codecs=opus'
      })
      mediaRecorderRef.current = mediaRecorder
      
      // Send audio chunks to server
      mediaRecorder.ondataavailable = async (event) => {
        if (event.data.size > 0 && wsRef.current?.readyState === WebSocket.OPEN && !isMuted) {
          // Convert to base64
          const reader = new FileReader()
          reader.onloadend = () => {
            const base64 = reader.result?.toString().split(',')[1]
            if (base64) {
              wsRef.current?.send(JSON.stringify({
                type: 'audio',
                audio: base64
              }))
            }
          }
          reader.readAsDataURL(event.data)
        }
      }
      
      // Start recording in chunks
      mediaRecorder.start(100) // 100ms chunks
    } catch (error) {
      console.error('Error accessing microphone:', error)
    }
  }

  const handleEndCall = () => {
    // Stop audio capture
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop()
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach(track => track.stop())
    }
    
    // Send end call message
    if (wsRef.current) {
      wsRef.current.send(JSON.stringify({ type: 'end_call' }))
    }
    
    // Clear transcript
    setTranscript([])
    
    onEndCall()
  }

  const toggleMute = () => {
    setIsMuted(!isMuted)
    
    // Mute/unmute microphone
    if (mediaStreamRef.current) {
      const audioTrack = mediaStreamRef.current.getAudioTracks()[0]
      if (audioTrack) {
        audioTrack.enabled = isMuted // Note: enabled=false means muted
      }
    }
  }

  if (!sessionId) {
    // Character selection screen
    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.9, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          exit={{ scale: 0.9, opacity: 0 }}
          className="bg-white rounded-xl p-6 max-w-md w-full"
          onClick={(e) => e.stopPropagation()}
        >
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-2xl font-bold">Call a Host</h2>
            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600"
            >
              <X className="h-6 w-6" />
            </button>
          </div>

          <p className="text-gray-600 mb-6">
            Choose which host you'd like to talk with:
          </p>

          <div className="space-y-3">
            {characters.map((character) => (
              <button
                key={character.id}
                onClick={() => onSelectCharacter(character.id)}
                disabled={isLoading}
                className={`w-full p-4 rounded-lg border-2 text-left transition-all ${
                  selectedCharacter === character.id
                    ? 'border-primary-500 bg-primary-50'
                    : 'border-gray-200 hover:border-primary-300'
                }`}
              >
                <h3 className="font-semibold">{character.name}</h3>
                <p className="text-sm text-gray-600">{character.role}</p>
              </button>
            ))}
          </div>

          {isLoading && (
            <div className="mt-6 flex items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-primary-600" />
              <span className="ml-2 text-gray-600">Connecting...</span>
            </div>
          )}
        </motion.div>
      </motion.div>
    )
  }

  // Call screen
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 bg-black bg-opacity-90 flex items-center justify-center z-50"
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.9, opacity: 0 }}
        className="text-center"
      >
        {isRinging ? (
          <>
            <motion.div
              animate={{
                scale: [1, 1.2, 1],
                opacity: [0.5, 1, 0.5],
              }}
              transition={{
                duration: 2,
                repeat: Infinity,
              }}
              className="w-32 h-32 bg-primary-500 rounded-full mx-auto mb-8 flex items-center justify-center"
            >
              <Phone className="h-16 w-16 text-white" />
            </motion.div>
            <h2 className="text-3xl font-bold text-white mb-2">Calling...</h2>
            <p className="text-gray-300">Connecting to the hosts</p>
          </>
        ) : (
          <>
            <div className="w-32 h-32 bg-green-500 rounded-full mx-auto mb-8 flex items-center justify-center">
              <Phone className="h-16 w-16 text-white" />
            </div>
            <h2 className="text-3xl font-bold text-white mb-2">Connected</h2>
            <p className="text-gray-300 mb-8">You're live with the hosts!</p>

            {/* Transcript */}
            {transcript.length > 0 && (
              <div className="mb-8 max-h-40 overflow-y-auto bg-gray-800 rounded-lg p-4 text-left">
                {transcript.slice(-5).map((item, index) => (
                  <div key={index} className="mb-2">
                    <span className={`text-sm font-medium ${
                      item.isUser ? 'text-blue-400' : 'text-green-400'
                    }`}>
                      {item.isUser ? 'You' : 'Host'}:
                    </span>
                    <span className="text-gray-300 text-sm ml-2">{item.text}</span>
                  </div>
                ))}
              </div>
            )}

            <div className="flex items-center justify-center space-x-4">
              <button
                onClick={toggleMute}
                className={`p-4 rounded-full ${
                  isMuted ? 'bg-red-500' : 'bg-gray-700'
                } text-white hover:opacity-80 transition-opacity`}
              >
                {isMuted ? (
                  <MicOff className="h-6 w-6" />
                ) : (
                  <Mic className="h-6 w-6" />
                )}
              </button>

              <button
                onClick={handleEndCall}
                className="p-4 rounded-full bg-red-500 text-white hover:bg-red-600 transition-colors"
              >
                <PhoneOff className="h-6 w-6" />
              </button>
            </div>
          </>
        )}
      </motion.div>
    </motion.div>
  )
}
