import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from '@/components/Layout'
import CreatePodcast from '@/pages/CreatePodcast'
import PodcastLibrary from '@/pages/PodcastLibrary'
import PodcastPlayer from '@/pages/PodcastPlayer'

function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Navigate to="/create" replace />} />
        <Route path="/create" element={<CreatePodcast />} />
        <Route path="/library" element={<PodcastLibrary />} />
        <Route path="/podcast/:id" element={<PodcastPlayer />} />
      </Routes>
    </Layout>
  )
}

export default App
