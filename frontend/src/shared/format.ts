export function formatClock(seconds: number): string {
  const s = Math.max(0, seconds)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

/** `false_dilemma` → `False dilemma`. Only ever shown in the disagree panel. */
export function humanizeMove(move: string): string {
  const words = move.replace(/_/g, ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

export function joinUrl(code: string): string {
  return `${location.origin}/join/${code}`
}
