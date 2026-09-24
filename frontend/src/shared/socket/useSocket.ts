import { useCallback, useEffect, useRef, useState } from 'react'

export type SocketStatus = 'connecting' | 'open' | 'reconnecting' | 'rejected'

type Options<E> = {
  /** Path under /ws, e.g. `/ws/participant`. */
  path: string
  /** Sent as the first frame; the server never reads credentials from the URL. */
  token?: string
  onEvent: (event: E) => void
  enabled?: boolean
}

const POLICY_VIOLATION = 1008
const MAX_BACKOFF_MS = 10_000

/**
 * A socket that reconnects with backoff. The server answers every (re)connect with a full
 * snapshot, so there is no replay logic here: callers just replace their state.
 */
export function useSocket<E extends { type: string }>({ path, token, onEvent, enabled = true }: Options<E>) {
  const [status, setStatus] = useState<SocketStatus>('connecting')
  const socketRef = useRef<WebSocket | null>(null)
  const onEventRef = useRef(onEvent)
  useEffect(() => {
    onEventRef.current = onEvent
  }, [onEvent])

  useEffect(() => {
    if (!enabled) return
    let attempt = 0
    let timer: ReturnType<typeof setTimeout> | undefined
    let stopped = false

    const connect = () => {
      const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
      const ws = new WebSocket(`${protocol}://${location.host}${path}`)
      socketRef.current = ws

      ws.onopen = () => {
        attempt = 0
        setStatus('open')
        ws.send(JSON.stringify({ type: 'join', token: token ?? '' }))
      }
      ws.onmessage = (message) => onEventRef.current(JSON.parse(message.data) as E)
      ws.onclose = (event) => {
        socketRef.current = null
        if (stopped) return
        if (event.code === POLICY_VIOLATION) {
          setStatus('rejected')
          return
        }
        setStatus('reconnecting')
        const delay = Math.min(MAX_BACKOFF_MS, 500 * 2 ** attempt++) * (0.75 + Math.random() / 2)
        timer = setTimeout(connect, delay)
      }
    }

    // A phone waking from sleep should not wait out the backoff.
    const onVisible = () => {
      if (document.visibilityState === 'visible' && !socketRef.current && !stopped) {
        clearTimeout(timer)
        connect()
      }
    }

    connect()
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      stopped = true
      clearTimeout(timer)
      document.removeEventListener('visibilitychange', onVisible)
      socketRef.current?.close()
    }
  }, [path, token, enabled])

  const send = useCallback((event: object): boolean => {
    const ws = socketRef.current
    if (ws?.readyState !== WebSocket.OPEN) return false
    ws.send(JSON.stringify(event))
    return true
  }, [])

  return { status, send }
}
