import { forwardRef } from 'react'

interface VideoPlayerProps {
  src: string
  poster?: string
  onPlay?: () => void
  onPause?: () => void
  onEnded?: () => void
}

const VideoPlayer = forwardRef<HTMLVideoElement, VideoPlayerProps>(
  ({ src, poster, onPlay, onPause, onEnded }, ref) => {
    return (
      <div className="relative aspect-video bg-black">
        <video
          ref={ref}
          src={src}
          poster={poster}
          controls
          className="w-full h-full object-contain"
          onPlay={onPlay}
          onPause={onPause}
          onEnded={onEnded}
        >
          Your browser does not support the video tag.
        </video>
      </div>
    )
  }
)

VideoPlayer.displayName = 'VideoPlayer'

export default VideoPlayer
