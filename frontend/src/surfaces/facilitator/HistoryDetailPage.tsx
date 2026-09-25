import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { SessionDetail } from '../../shared/api/types'
import { PooledRevealTable } from '../../shared/ui/PooledRevealTable'
import { formatDateTime, STATUS_LABEL } from './history'
import { useStaff } from './staffApi'

const ROOM_KIND: Record<string, string> = {
  arm_a: 'plain',
  arm_b: 'conversational',
  moderated: 'tool speaking',
  unmoderated: 'tool silent',
}

type RoundConfig = {
  topic?: { title?: string; proposition?: string }
  arms?: string[]
  pairs?: number // Sessions from before rooms were chosen one by one.
  char_cap?: number
  messages_per_person?: number
  round_seconds?: number
}

/**
 * One past session: its configuration, the reveal recomputed from the decision log, and the
 * transcript per room when the session ran with message storage on.
 */
export function HistoryDetailPage() {
  const id = useParams().id ?? ''
  const api = useStaff()
  const [detail, setDetail] = useState<SessionDetail | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.historyDetail(id).then(setDetail).catch((e: Error) => setError(e.message))
  }, [api, id])

  if (error) return <p className="error">{error}</p>
  if (!detail) return <p className="muted">Loading…</p>

  const round = (detail.config as { round?: RoundConfig }).round ?? {}
  const frozen = (detail.config as { frozen?: Record<string, unknown> }).frozen ?? {}

  return (
    <>
      <div className="page-title">
        <h1>
          {round.topic?.title ?? 'Session'} <span className="phase">{STATUS_LABEL[detail.status]}</span>
        </h1>
        {detail.status === 'live' && <Link to={`/console/sessions/${detail.id}`}>Open live console</Link>}
      </div>
      {detail.status === 'interrupted' && (
        <p className="warn">The server stopped during this round, so it has no end time. Counts cover what was recorded.</p>
      )}

      <div className="grid">
        <section className="panel frozen">
          <h3>Settings</h3>
          <dl>
            <dt>Started</dt>
            <dd>{formatDateTime(detail.started_at)}</dd>
            <dt>Ended</dt>
            <dd>{formatDateTime(detail.ended_at)}</dd>
            <dt>Proposition</dt>
            <dd>{round.topic?.proposition ?? '—'}</dd>
            <dt>People / rooms</dt>
            <dd>
              {detail.headcount ?? '—'} / {round.arms ? `${round.arms.length} (${round.arms.map((a) => (a === 'arm_b' ? 'B' : 'A')).join(' ')})` : round.pairs ? `${round.pairs * 2} (in pairs)` : '—'}
            </dd>
            <dt>Scarcity</dt>
            <dd>
              {round.char_cap ?? '—'} chars · {round.messages_per_person ?? '—'} messages ·{' '}
              {round.round_seconds ? `${round.round_seconds / 60} min` : '—'}
            </dd>
            <dt>Classifier</dt>
            <dd>
              {String(frozen.classifier_backend ?? '—')} · threshold {String(frozen.threshold ?? '—')}
            </dd>
            <dt>Copy set</dt>
            <dd>
              <code>{String(frozen.copy_hash ?? '—')}</code>
            </dd>
          </dl>
        </section>
        <section className="panel">
          <h3>Reveal</h3>
          <PooledRevealTable reveal={detail.reveal} detailed />
        </section>
      </div>

      <h2>Transcript</h2>
      {!detail.stored_messages ? (
        <p className="muted">
          This session ran with message storage off, so no text was kept. Only the decision log
          and the counts above exist.
        </p>
      ) : detail.rooms.length === 0 ? (
        <p className="muted">No messages were posted.</p>
      ) : (
        <div className="grid">
          {detail.rooms.map((room) => (
            <section key={room.label} className="panel transcript">
              <h3>
                Room {room.label} <span className="phase">{ROOM_KIND[room.condition] ?? room.condition}</span>
              </h3>
              <p className="muted">{room.participants.join(', ')}</p>
              <ol>
                {room.messages.map((m, i) => (
                  <li key={i}>
                    <span className="muted">
                      {new Date(m.posted_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })} ·{' '}
                      {m.pseudonym}
                    </span>
                    <p>{m.text}</p>
                  </li>
                ))}
              </ol>
            </section>
          ))}
        </div>
      )}
    </>
  )
}
