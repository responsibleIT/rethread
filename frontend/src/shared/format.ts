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

/** "just now", "1 min ago", "4 min ago". A phone clock slightly ahead of the server reads as now. */
export function timeAgo(iso: string, now: number): string {
  const minutes = Math.floor((now - Date.parse(iso)) / 60_000)
  if (!(minutes >= 1)) return 'just now'
  return `${minutes} min ago`
}
