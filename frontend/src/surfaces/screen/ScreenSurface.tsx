import { QRCodeSVG } from 'qrcode.react'
import { useCallback, useState } from 'react'
import { useParams } from 'react-router-dom'
import type { ScreenEvent, ScreenState } from '../../shared/api/types'
import { formatClock, joinUrl } from '../../shared/format'
import { useSocket } from '../../shared/socket/useSocket'
import { PooledRevealTable } from '../../shared/ui/PooledRevealTable'
import { TemperatureIcon } from './TemperatureIcon'
import './screen.css'

/**
 * The room screen. Read-only, no interaction at all: nothing here can be clicked into a bad
 * state by someone brushing the laptop. Topic, clock, total messages and the room's temperature,
 * then the pooled reveal.
 */
export default function ScreenSurface() {
  const code = (useParams().code ?? '').toUpperCase()
  const [state, setState] = useState<ScreenState | null>(null)

  const onEvent = useCallback((event: ScreenEvent) => {
    if (event.type === 'screen_state') setState(event)
    else if (event.type === 'clock_tick') setState((s) => s && { ...s, remaining_seconds: event.remaining_seconds })
  }, [])
  const { status } = useSocket<ScreenEvent>({ path: `/ws/screen/${code}`, onEvent })

  if (status === 'rejected') return <main className="screen"><p>No session with code {code}.</p></main>
  if (!state) return <main className="screen" />

  return (
    <main className="screen">
      {state.phase === 'lobby' && (
        <div className="screen-lobby">
          <QRCodeSVG value={joinUrl(state.join_code)} size={360} />
          <div>
            <p className="screen-label">Scan to join, or go to</p>
            <p className="screen-url">{location.host}</p>
            <p className="screen-label">and enter</p>
            <p className="screen-code">{state.join_code}</p>
            <p className="screen-label">{state.headcount} joined</p>
          </div>
        </div>
      )}

      {state.phase === 'round' && (
        <div className="screen-round">
          <p className="screen-proposition">{state.topic?.proposition}</p>
          <p className="screen-clock">{formatClock(state.remaining_seconds)}</p>
          <p className="screen-label">{state.total_messages} messages so far, across everyone</p>
          <TemperatureIcon level={state.temperature} />
        </div>
      )}

      {state.phase === 'ended' && (
        <div className="screen-reveal">
          <div className="screen-reveal-head">
            <h1>What the tool did</h1>
            <div className="screen-peak">
              <p className="screen-label">Hottest it got</p>
              <TemperatureIcon level={state.peak_temperature} size={96} />
            </div>
          </div>
          {state.reveal && <PooledRevealTable reveal={state.reveal} />}
        </div>
      )}
    </main>
  )
}
