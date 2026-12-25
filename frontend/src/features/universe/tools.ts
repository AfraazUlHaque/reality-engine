import type { Tool } from '../../app/store'
import type { IconName } from '../../components/Icon'

export const TOOLS: Array<{ id: Tool; label: string; key: string; icon: IconName }> = [
  { id: 'select', label: 'Select an organism', key: 'V', icon: 'cursor' },
  { id: 'wound', label: 'Wound: cut part of an organism away', key: 'W', icon: 'wound' },
  { id: 'seed', label: 'Seed a new organism', key: 'O', icon: 'seed' },
  { id: 'bloom', label: 'Resource bloom', key: 'B', icon: 'bloom' },
  { id: 'meteor', label: 'Meteor strike', key: 'M', icon: 'meteor' },
  { id: 'rock', label: 'Raise a rock barrier', key: 'K', icon: 'rock' },
  { id: 'erase', label: 'Remove rock', key: 'E', icon: 'erase' },
]

const BRUSHED: Tool[] = ['bloom', 'meteor', 'rock', 'erase']

export const hasBrush = (tool: Tool) => BRUSHED.includes(tool)
