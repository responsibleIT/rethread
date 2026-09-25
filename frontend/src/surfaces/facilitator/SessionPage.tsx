import { QRCodeSVG } from 'qrcode.react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import type { ConsoleEvent, ConsoleState, Topic } from '../../shared/api/types'
import { formatClock, joinUrl } from '../../shared/format'
import { useSocket } from '../../shared/socket/useSocket'
import { ConnectionBanner } from '../../shared/ui/ConnectionBanner'
import { CopyLink } from '../../shared/ui/CopyLink'
import { PooledRevealTable } from '../../shared/ui/PooledRevealTable'
import { DebugChecks } from './DebugChecks'
import { FrozenConfigPanel } from './FrozenConfigPanel'
import { StartForm } from './StartForm'
import { useStaff } from './staffApi'

export function SessionPage() {
  const id = useParams().id ?? ''
  const api = useStaff()
  const navigate = useNavigate()
  const [state, setState] = useState<ConsoleState | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [showQr, setShowQr] = useState(false)

  const onEvent = useCallback((event: ConsoleEvent) => {
    if (event.type === 'console_state') setState(event)
    else if (event.type === 'clock_tick') setState((s) => s && { ...s, remaining_seconds: event.remaining_seconds })
    else if (event.type === 'debug_check')
      setState((s) => s && { ...s, debug_checks: [event.check, ...(s.debug_checks ?? [])].slice(0, 200) })
  }, [])
  const { status } = useSocket<ConsoleEvent>({ path: `/ws/facilitator/${id}`, token: api.token, onEvent })

  const act = (fn: () => Promise<unknown>) => () => {
    setError(null)
    fn().catch((e: Error) => setError(e.message))
  }

  if (status === 'rejected') return <p className="error">This session is not in memory any more.</p>
  if (!state) return <p className="muted">Connecting…</p>

  return (
    <>
      <ConnectionBanner status={status} />
      <div className="page-title">
        <h1>
          Session <code>{state.join_code}</code> <span className="phase">{state.phase}</span>
        </h1>
        <Link to={`/screen/${state.join_code}`} target="_blank">
          Open room screen ↗
        </Link>
      </div>
      {error && <p className="error">{error}</p>}

      {state.phase === 'lobby' && (
        <div className="grid">
          <section className="panel join">
            <QRCodeSVG value={joinUrl(state.join_code)} size={180} />
            <CopyLink url={joinUrl(state.join_code)} />
            <p>
              <strong>{state.headcount}</strong> in the lobby
            </p>
            <button
              onClick={act(async () => {
                if (!confirm('Discard this session? Anyone in the lobby is sent back to the start.')) return
                await api.closeSession(id)
                navigate('/console')
              })}
            >
              Discard session
            </button>
          </section>
          <LobbyStart state={state} onError={setError} />
          <FrozenConfigPanel />
        </div>
      )}

      {state.phase === 'round' && (
        <div className="grid">
          <section className="panel">
            <p className="muted">{state.topic?.title}</p>
            <p className="console-clock">{formatClock(state.remaining_seconds)}</p>
            <div className="row">
              <button onClick={act(() => api.setAssist(id, !state.assist_on))}>
                {state.assist_on ? 'Turn assist off' : 'Turn assist back on'}
              </button>
              <button onClick={act(() => api.endRound(id))}>End round now</button>
              {/* Late joiners are seated in the smallest room. */}
              <button onClick={() => setShowQr(true)}>Show join QR</button>
            </div>
            {!state.assist_on && <p className="warn">Assist is off: the tool is silent in every room.</p>}
          </section>
          {/* Message counts per room and nothing else: no content, no flags, no condition. */}
          <section className="panel">
            <h3>Messages per room</h3>
            <table className="list">
              <tbody>
                {state.rooms.map((r) => (
                  <tr key={r.label}>
                    <td>
                      Room {r.label} <span className="muted">· {r.arm === 'arm_b' ? 'B conversational' : 'A plain'}</span>
                    </td>
                    <td className="muted">{r.size} people</td>
                    <td className="num">{r.message_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>
      )}

      {state.debug_checks && state.phase !== 'lobby' && <DebugChecks checks={state.debug_checks} />}

      {showQr && state.phase === 'round' && <JoinQrOverlay code={state.join_code} onClose={() => setShowQr(false)} />}

      {state.phase === 'ended' && (
        <section className="panel">
          <h3>Reveal</h3>
          {state.reveal && <PooledRevealTable reveal={state.reveal} detailed />}
          <div className="row" style={{ marginTop: 16 }}>
            <button
              onClick={act(async () => {
                await api.closeSession(id)
                navigate('/console')
              })}
            >
              Close session
            </button>
            <Link to={`/console/history/${id}`}>View in history</Link>
          </div>
        </section>
      )}
    </>
  )
}

function LobbyStart({ state, onError }: { state: ConsoleState; onError: (e: string) => void }) {
  const api = useStaff()
  const [topics, setTopics] = useState<Topic[] | null>(null)
  useEffect(() => {
    api.topics().then(setTopics).catch((e: Error) => onError(e.message))
  }, [api, onError])

  if (!topics) return null
  if (topics.length === 0) {
    return (
      <section className="panel">
        <p>
          The topic library is empty. <Link to="/console/topics">Add a topic</Link> first.
        </p>
      </section>
    )
  }
  return (
    <StartForm
      topics={topics}
      headcount={state.headcount}
      proposedRooms={state.proposed_rooms}
      minRooms={state.min_rooms}
      maxRooms={state.max_rooms}
      minHeadcount={state.min_headcount}
      defaults={state.round_defaults}
      onStart={(body) => api.start(state.session_id, body).then(() => undefined).catch((e: Error) => onError(e.message))}
    />
  )
}

function JoinQrOverlay({ code, onClose }: { code: string; onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="modal-backdrop" onClick={onClose} role="dialog" aria-label="Join this session">
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <QRCodeSVG value={joinUrl(code)} size={320} />
        <p className="qr-code">{code}</p>
        <CopyLink url={joinUrl(code)} />
        <p className="muted">They will be seated in the room with the fewest people.</p>
        <button onClick={onClose}>Close</button>
      </div>
    </div>
  )
}
