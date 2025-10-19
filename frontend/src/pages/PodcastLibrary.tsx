import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Play, Clock, Users, AlertCircle, Loader2, Trash2 } from 'lucide-react'
import { format } from 'date-fns'
import { podcastsApi, PodcastResponse } from '@/services/api'

export default function PodcastLibrary() {
  const [page, setPage] = useState(1)
  const pageSize = 12

  const { data, isLoading, error } = useQuery({
    queryKey: ['podcasts', page],
    queryFn: async () => {
      const response = await podcastsApi.list(page, pageSize)
      return response.data
    },
  })

  const getStatusBadge = (status: PodcastResponse['status']) => {
    switch (status) {
      case 'completed':
        return <span className="px-2 py-1 text-xs font-medium bg-green-100 text-green-800 rounded-full">Ready</span>
      case 'failed':
        return <span className="px-2 py-1 text-xs font-medium bg-red-100 text-red-800 rounded-full">Failed</span>
      case 'pending':
      case 'generating_script':
      case 'generating_audio':
      case 'generating_video':
        return (
          <span className="px-2 py-1 text-xs font-medium bg-yellow-100 text-yellow-800 rounded-full flex items-center">
            <Loader2 className="h-3 w-3 mr-1 animate-spin" />
            Generating
          </span>
        )
      default:
        return null
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="h-8 w-8 animate-spin text-primary-600" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-96">
        <AlertCircle className="h-12 w-12 text-red-500 mb-4" />
        <p className="text-lg text-gray-700">Failed to load podcasts</p>
      </div>
    )
  }

  const podcasts = data?.podcasts || []
  const totalPages = Math.ceil((data?.total || 0) / pageSize)

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">My Podcasts</h1>
        <p className="text-gray-600">View and manage your generated AI podcasts</p>
      </div>

      {podcasts.length === 0 ? (
        <div className="text-center py-12">
          <p className="text-gray-500 mb-4">You haven't created any podcasts yet</p>
          <Link to="/create" className="btn-primary">
            Create Your First Podcast
          </Link>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {podcasts.map((podcast, index) => (
              <motion.div
                key={podcast.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: index * 0.1 }}
              >
                <Link
                  to={`/podcast/${podcast.id}`}
                  className="card hover:shadow-md transition-shadow block h-full"
                >
                  <div className="p-6">
                    <div className="flex items-start justify-between mb-4">
                      <h3 className="text-lg font-semibold text-gray-900 line-clamp-2 flex-1">
                        {podcast.title}
                      </h3>
                      {getStatusBadge(podcast.status)}
                    </div>

                    <div className="space-y-2 text-sm text-gray-600">
                      <div className="flex items-center">
                        <Users className="h-4 w-4 mr-2" />
                        <span className="line-clamp-1">
                          {podcast.characters.map(c => c.name).join(', ')}
                        </span>
                      </div>
                      <div className="flex items-center">
                        <Clock className="h-4 w-4 mr-2" />
                        <span>{format(new Date(podcast.created_at), 'MMM d, yyyy')}</span>
                      </div>
                    </div>

                    {podcast.status === 'completed' && (
                      <div className="mt-4 flex items-center text-primary-600">
                        <Play className="h-4 w-4 mr-1" />
                        <span className="text-sm font-medium">Play Podcast</span>
                      </div>
                    )}

                    {podcast.error && (
                      <div className="mt-4 text-sm text-red-600">
                        Error: {podcast.error}
                      </div>
                    )}
                  </div>
                </Link>
              </motion.div>
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="mt-8 flex justify-center">
              <nav className="flex space-x-2">
                <button
                  onClick={() => setPage(p => Math.max(1, p - 1))}
                  disabled={page === 1}
                  className="btn-secondary"
                >
                  Previous
                </button>
                <span className="flex items-center px-4 text-sm text-gray-700">
                  Page {page} of {totalPages}
                </span>
                <button
                  onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  className="btn-secondary"
                >
                  Next
                </button>
              </nav>
            </div>
          )}
        </>
      )}
    </div>
  )
}
