import type { SocketStatus } from '../socket/useSocket'

/** A quiet banner, never a modal: a dropped socket is routine on a phone. */
export function ConnectionBanner({ status }: { status: SocketStatus }) {
  if (status !== 'reconnecting') return null
  return (
    <div role="status" style={{ padding: '0.4rem 1rem', background: 'var(--surface-2)', fontSize: '0.85rem', textAlign: 'center' }}>
      Reconnecting…
    </div>
  )
}
