import type { SessionSummary } from '../../shared/api/types'

export const STATUS_LABEL: Record<SessionSummary['status'], string> = {
  live: 'live',
  ended: 'ended',
  interrupted: 'interrupted',
  not_started: 'never started',
  discarded: 'discarded',
}

export function formatDateTime(iso: string | null | undefined): string {
  return iso ? new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '—'
}
