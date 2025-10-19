import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { Phone, PhoneOff, X, Loader2 } from 'lucide-react'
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
  const [isRinging, setIsRinging] = useState(false)
  const [agentUrl, setAgentUrl] = useState<string | null>(null)
  const wsRef = useRef<WebSocket | null>(null)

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
          // No need to start audio capture - iframe handles it
        } else if (data.type === 'embed_url') {
          // Save the URL
          setAgentUrl(data.url)
          // Open the agent URL in a new window
          const agentWindow = window.open(data.url, '_blank', 'width=800,height=600')
          if (agentWindow) {
            console.log('Opened agent window:', data.url)
          } else {
            console.error('Failed to open agent window - popup blocked?')
          }
        } else if (data.type === 'audio_response') {
          // Ignore - iframe handles audio
        } else if (data.type === 'transcript') {
          // Ignore - iframe handles transcripts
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
    }
  }, [sessionId])

  const playRingingSound = async () => {
    // Simple ringing sound - could be replaced with an actual audio file
    const audioContext = new AudioContext()
    const oscillator = audioContext.createOscillator()
    const gainNode = audioContext.createGain()
    
    oscillator.connect(gainNode)
    gainNode.connect(audioContext.destination)
    
    oscillator.frequency.value = 440 // A4 note
    gainNode.gain.setValueAtTime(0.3, audioContext.currentTime)
    gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.5)
    
    oscillator.start(audioContext.currentTime)
    oscillator.stop(audioContext.currentTime + 0.5)
  }


  const handleEndCall = () => {
    // Send end call message
    if (wsRef.current) {
      wsRef.current.send(JSON.stringify({ type: 'end_call' }))
    }
    
    onEndCall()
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
          <div className="bg-white rounded-xl p-6 max-w-md w-full mx-4">
            <div className="flex items-center justify-between mb-6">
              <div className="w-16 h-16 bg-green-500 rounded-full flex items-center justify-center">
                <Phone className="h-8 w-8 text-white" />
              </div>
              <button
                onClick={handleEndCall}
                className="p-3 rounded-full bg-red-500 text-white hover:bg-red-600 transition-colors"
              >
                <PhoneOff className="h-6 w-6" />
              </button>
            </div>

            <h2 className="text-2xl font-bold text-gray-900 mb-2">Connected!</h2>
            <p className="text-gray-600 mb-6">You're live with the hosts!</p>

            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <p className="text-blue-800 font-medium mb-2">
                📞 Your call has opened in a new window
              </p>
              <p className="text-blue-700 text-sm mb-3">
                If the window didn't open, please check your browser's popup blocker settings.
              </p>
              {agentUrl && (
                <button
                  onClick={() => window.open(agentUrl, '_blank')}
                  className="w-full bg-blue-600 text-white py-2 px-4 rounded hover:bg-blue-700 transition-colors text-sm font-medium"
                >
                  Open Call Window
                </button>
              )}
            </div>

            <p className="text-sm text-gray-500 mt-4 text-center">
              Close this dialog when you're done with your call
            </p>
          </div>
        )}
      </motion.div>
    </motion.div>
  )
}
