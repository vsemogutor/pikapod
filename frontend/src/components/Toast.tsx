import * as ToastPrimitive from '@radix-ui/react-toast'
import { X } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'

interface ToastProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  message: string
  type?: 'success' | 'error' | 'info'
}

export default function Toast({ open, onOpenChange, message, type = 'info' }: ToastProps) {
  const getTypeStyles = () => {
    switch (type) {
      case 'success':
        return 'bg-green-50 text-green-800 border-green-200'
      case 'error':
        return 'bg-red-50 text-red-800 border-red-200'
      default:
        return 'bg-blue-50 text-blue-800 border-blue-200'
    }
  }

  return (
    <ToastPrimitive.Provider>
      <AnimatePresence>
        {open && (
          <ToastPrimitive.Root
            open={open}
            onOpenChange={onOpenChange}
            asChild
            forceMount
          >
            <motion.div
              initial={{ opacity: 0, y: 50 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 50 }}
              className={`fixed bottom-4 right-4 z-50 rounded-lg border p-4 shadow-lg max-w-sm ${getTypeStyles()}`}
            >
              <div className="flex items-start">
                <div className="flex-1">
                  <ToastPrimitive.Description className="text-sm font-medium">
                    {message}
                  </ToastPrimitive.Description>
                </div>
                <ToastPrimitive.Action asChild altText="Close">
                  <button
                    className="ml-4 inline-flex h-4 w-4 items-center justify-center rounded-sm opacity-70 hover:opacity-100 focus:outline-none"
                    onClick={() => onOpenChange(false)}
                  >
                    <X className="h-4 w-4" />
                  </button>
                </ToastPrimitive.Action>
              </div>
            </motion.div>
          </ToastPrimitive.Root>
        )}
      </AnimatePresence>
      <ToastPrimitive.Viewport />
    </ToastPrimitive.Provider>
  )
}
