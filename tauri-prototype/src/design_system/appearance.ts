import { useSyncExternalStore } from 'react'

export const appearances = ['system', 'light', 'dark'] as const
export type Appearance = typeof appearances[number]

export function isAppearance(value: unknown): value is Appearance {
  return appearances.some(mode => mode === value)
}

const storageKey = 'drive-catalog.appearance'
const system = window.matchMedia('(prefers-color-scheme: dark)')
const listeners = new Set<() => void>()

function initialAppearance(): Appearance {
  try {
    const value = localStorage.getItem(storageKey)
    return isAppearance(value) ? value : 'system'
  } catch {
    return 'system'
  }
}

let choice = initialAppearance()
function applyAppearance() {
  document.documentElement.dataset.theme = choice === 'system' ? (system.matches ? 'dark' : 'light') : choice
}

applyAppearance()
system.addEventListener('change', applyAppearance)

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

export function useAppearance() {
  return useSyncExternalStore(subscribe, () => choice)
}

export function setAppearance(value: Appearance) {
  if (value === choice) return
  choice = value
  try {
    localStorage.setItem(storageKey, value)
  } catch {
    // The choice still applies for this window if storage is unavailable.
  }
  applyAppearance()
  listeners.forEach(listener => listener())
}
