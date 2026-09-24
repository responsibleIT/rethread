import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { ConsoleState } from '../../shared/api/types'
import { useStaff } from './staffApi'

export function SessionsPage() {
  const api = useStaff()
  const navigate = useNavigate()
  const [sessions, setSessions] = useState<ConsoleState[]>([])
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(() => {
    api.sessions().then(setSessions).catch((e: Error) => setError(e.message))
  }, [api])
  useEffect(reload, [reload])

  const close = async (s: ConsoleState) => {
    const question =
      s.phase === 'lobby'
        ? `Discard session ${s.join_code}? Anyone in the lobby is sent back to the start.`
        : `Close session ${s.join_code}? Its record stays in History.`
    if (!confirm(question)) return
    await api.closeSession(s.session_id).catch((e: Error) => setError(e.message))
    reload()
  }

  const create = async () => {
    try {
      const session = await api.createSession()
      navigate(`/console/sessions/${session.id}`)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not create a session.')
    }
  }

  return (
    <>
      <div className="page-title">
        <h1>Live sessions</h1>
        <button className="primary" onClick={create}>
          New session
        </button>
      </div>
      {error && <p className="error">{error}</p>}
      {sessions.length === 0 ? (
        <p className="muted">
          No live sessions. Open one when the room starts to fill. Past sessions are in{' '}
          <Link to="/console/history">History</Link>.
        </p>
      ) : (
        <table className="list">
          <thead>
            <tr>
              <th>Code</th>
              <th>Phase</th>
              <th>People</th>
              <th>Topic</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {sessions.map((s) => (
              <tr key={s.session_id}>
                <td>
                  <Link to={`/console/sessions/${s.session_id}`}>{s.join_code}</Link>
                </td>
                <td>{s.phase}</td>
                <td>{s.headcount}</td>
                <td>{s.topic?.title ?? '—'}</td>
                <td>
                  {/* A running round is ended from its own page, where the clock is. */}
                  {s.phase !== 'round' && (
                    <button onClick={() => close(s)}>{s.phase === 'lobby' ? 'Discard' : 'Close'}</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
