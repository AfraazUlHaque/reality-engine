/** Interface state shared between screens. */
import { create } from 'zustand'
import type { BodyView } from '../types/api'

export type Tool = 'select' | 'meteor' | 'bloom' | 'wound' | 'seed' | 'rock' | 'erase'

export interface Toast {
  id: number
  message: string
  tone: 'info' | 'error'
}

/** localStorage is a convenience only; private windows may refuse it. */
export const remember = {
  read(key: string): string | null {
    try {
      return window.localStorage.getItem(`reality-engine.${key}`)
    } catch {
      return null
    }
  },
  write(key: string, value: string) {
    try {
      window.localStorage.setItem(`reality-engine.${key}`, value)
    } catch {
      // Not persisted; nothing else depends on it.
    }
  },
}

interface UiState {
  universeId: string | null
  selectedId: number | null
  tool: Tool
  radius: number
  archetype: string
  bodyView: BodyView
  mode: '2d' | '3d'
  toasts: Toast[]
  setUniverse: (id: string | null) => void
  select: (id: number | null) => void
  set: (patch: Partial<Pick<UiState, 'tool' | 'radius' | 'archetype' | 'bodyView' | 'mode'>>) => void
  notify: (message: string, tone?: Toast['tone']) => void
  dismiss: (id: number) => void
}

let toastId = 0

export const useUi = create<UiState>((set) => ({
  universeId: remember.read('universe'),
  selectedId: null,
  tool: 'select',
  radius: 8,
  archetype: 'aster',
  bodyView: 'rgba',
  mode: '2d',
  toasts: [],
  setUniverse: (id) => {
    if (id) remember.write('universe', id)
    set({ universeId: id, selectedId: null })
  },
  select: (id) => set({ selectedId: id }),
  set: (patch) => set(patch),
  notify: (message, tone = 'info') => {
    const id = ++toastId
    set((s) => ({ toasts: [...s.toasts.slice(-3), { id, message, tone }] }))
    window.setTimeout(() => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })), 4500)
  },
  dismiss: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}))
