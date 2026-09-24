import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import type { SessionSummary } from '../../shared/api/types'
import { formatDateTime, STATUS_LABEL } from './history'
import { useStaff } from './staffApi'

/** Every session in the database, newest first. Survives restarts; live state does not. */
export function HistoryPage() {
  const api = useStaff()
  const [sessions, setSessions] = useState<SessionSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.history().then(setSessions).catch((e: Error) => setError(e.message))
  }, [api])

  return (
    <>
      <div className="page-title">
        <h1>History</h1>
      </div>
      {error && <p className="error">{error}</p>}
      {sessions?.length === 0 && <p className="muted">No sessions recorded yet.</p>}
      {sessions && sessions.length > 0 && (
        <table className="list">
          <thead>
            <tr>
              <th>Started</th>
              <th>Topic</th>
              <th>Status</th>
              <th>People</th>
              <th>Messages</th>
            </tr>
          </thead>
          <tbody>
            {sessions.map((s) => (
              <tr key={s.id}>
                <td>
                  <Link to={`/console/history/${s.id}`}>{formatDateTime(s.started_at ?? s.created_at)}</Link>
                </td>
                <td>{s.topic_title ?? '—'}</td>
                <td>{STATUS_LABEL[s.status]}</td>
                <td>{s.headcount ?? '—'}</td>
                <td>{s.messages}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
