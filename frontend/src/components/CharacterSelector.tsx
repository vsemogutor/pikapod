import { Character } from '@/services/api'
import { Check } from 'lucide-react'
import { motion } from 'framer-motion'

interface CharacterSelectorProps {
  characters: Character[]
  selectedIds: string[]
  onSelectionChange: (ids: string[]) => void
  maxSelection?: number
}

export default function CharacterSelector({
  characters,
  selectedIds,
  onSelectionChange,
  maxSelection = 4,
}: CharacterSelectorProps) {
  const toggleCharacter = (id: string) => {
    if (selectedIds.includes(id)) {
      onSelectionChange(selectedIds.filter((cId) => cId !== id))
    } else if (selectedIds.length < maxSelection) {
      onSelectionChange([...selectedIds, id])
    }
  }

  const getRoleColor = (role: string) => {
    if (role.toLowerCase().includes('host')) return 'bg-primary-100 text-primary-800'
    if (role.toLowerCase().includes('co-host')) return 'bg-secondary-100 text-secondary-800'
    if (role.toLowerCase().includes('ai')) return 'bg-purple-100 text-purple-800'
    return 'bg-gray-100 text-gray-800'
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {characters.map((character) => {
        const isSelected = selectedIds.includes(character.id)
        const isDisabled = !isSelected && selectedIds.length >= maxSelection

        return (
          <motion.button
            key={character.id}
            type="button"
            onClick={() => toggleCharacter(character.id)}
            disabled={isDisabled}
            className={`relative p-4 rounded-lg border-2 text-left transition-all ${
              isSelected
                ? 'border-primary-500 bg-primary-50'
                : isDisabled
                ? 'border-gray-200 bg-gray-50 opacity-50 cursor-not-allowed'
                : 'border-gray-200 hover:border-primary-300 bg-white'
            }`}
            whileHover={!isDisabled ? { scale: 1.02 } : {}}
            whileTap={!isDisabled ? { scale: 0.98 } : {}}
          >
            {isSelected && (
              <div className="absolute top-2 right-2">
                <div className="bg-primary-500 rounded-full p-1">
                  <Check className="h-4 w-4 text-white" />
                </div>
              </div>
            )}
            
            <h3 className="font-semibold text-gray-900 mb-1">{character.name}</h3>
            <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium mb-2 ${getRoleColor(character.role)}`}>
              {character.role}
            </span>
            <p className="text-sm text-gray-600 line-clamp-2">{character.description}</p>
          </motion.button>
        )
      })}
    </div>
  )
}
