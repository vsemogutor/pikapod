import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Sparkles, Clock, Users, Loader2 } from 'lucide-react'
import { podcastsApi, charactersApi, Character, PodcastRequest } from '@/services/api'
import CharacterSelector from '@/components/CharacterSelector'
import Toast from '@/components/Toast'

export default function CreatePodcast() {
  const navigate = useNavigate()
  const [prompt, setPrompt] = useState('')
  const [title, setTitle] = useState('')
  const [selectedCharacters, setSelectedCharacters] = useState<string[]>([])
  const [lengthMinutes, setLengthMinutes] = useState(3)
  const [showToast, setShowToast] = useState(false)
  const [toastMessage, setToastMessage] = useState('')

  // Fetch available characters
  const { data: characters = [] } = useQuery({
    queryKey: ['characters'],
    queryFn: async () => {
      const response = await charactersApi.list()
      return response.data
    },
  })

  // Create podcast mutation
  const createPodcast = useMutation({
    mutationFn: (data: PodcastRequest) => podcastsApi.generate(data),
    onSuccess: (response) => {
      setToastMessage('Podcast generation started!')
      setShowToast(true)
      setTimeout(() => {
        navigate(`/podcast/${response.data.id}`)
      }, 1500)
    },
    onError: () => {
      setToastMessage('Failed to create podcast. Please try again.')
      setShowToast(true)
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    
    if (!prompt.trim()) {
      setToastMessage('Please enter a podcast topic')
      setShowToast(true)
      return
    }
    
    if (selectedCharacters.length < 2) {
      setToastMessage('Please select at least 2 characters')
      setShowToast(true)
      return
    }

    createPodcast.mutate({
      prompt,
      title: title.trim() || undefined,
      character_ids: selectedCharacters,
      length_minutes: lengthMinutes,
    })
  }

  return (
    <div className="max-w-4xl mx-auto">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
      >
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-gray-900 mb-4">
            Create Your AI Podcast
          </h1>
          <p className="text-lg text-gray-600">
            Tell us what you want to hear about, and we'll create an engaging podcast for you
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Prompt Input */}
          <div className="card p-6">
            <label htmlFor="prompt" className="label flex items-center mb-2">
              <Sparkles className="h-4 w-4 mr-1 text-primary-600" />
              What should your podcast be about?
            </label>
            <textarea
              id="prompt"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              rows={4}
              className="input resize-none"
              placeholder="E.g., Discuss the latest AI breakthroughs with humor and insights, focusing on how they'll impact everyday life..."
              required
            />
          </div>

          {/* Title Input */}
          <div className="card p-6">
            <label htmlFor="title" className="label">
              Podcast Title (Optional)
            </label>
            <input
              id="title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="input"
              placeholder="E.g., AI Revolution: Breaking Down the Latest Breakthroughs"
            />
          </div>

          {/* Character Selection */}
          <div className="card p-6">
            <label className="label flex items-center mb-4">
              <Users className="h-4 w-4 mr-1 text-primary-600" />
              Select Podcast Hosts (Choose 2-4)
            </label>
            <CharacterSelector
              characters={characters}
              selectedIds={selectedCharacters}
              onSelectionChange={setSelectedCharacters}
              maxSelection={4}
            />
          </div>

          {/* Length Slider */}
          <div className="card p-6">
            <label className="label flex items-center mb-4">
              <Clock className="h-4 w-4 mr-1 text-primary-600" />
              Podcast Length: {lengthMinutes} minutes
            </label>
            <div className="px-2">
              <input
                type="range"
                min={1}
                max={10}
                value={lengthMinutes}
                onChange={(e) => setLengthMinutes(Number(e.target.value))}
                className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-primary-600"
              />
              <div className="flex justify-between text-xs text-gray-500 mt-1">
                <span>1 min</span>
                <span>5 min</span>
                <span>10 min</span>
              </div>
            </div>
          </div>

          {/* Submit Button */}
          <motion.button
            type="submit"
            disabled={createPodcast.isPending}
            className="btn-primary w-full py-3 text-base font-semibold"
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
          >
            {createPodcast.isPending ? (
              <>
                <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                Creating Your Podcast...
              </>
            ) : (
              <>
                <Sparkles className="mr-2 h-5 w-5" />
                Generate Podcast
              </>
            )}
          </motion.button>
        </form>

        <Toast
          open={showToast}
          onOpenChange={setShowToast}
          message={toastMessage}
        />
      </motion.div>
    </div>
  )
}
