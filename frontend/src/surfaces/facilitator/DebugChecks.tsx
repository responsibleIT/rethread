import type { DebugCheck } from '../../shared/api/types'

const OUTCOME_LABEL: Record<string, string> = {
  shown: 'card shown',
  no_flag: 'clean',
  below_threshold: 'below threshold',
  failed_open: 'failed open',
  suppressed_unmoderated: 'silent (unmoderated, before the two arms)',
  suppressed_assist_off: 'silent (assist off)',
  suppressed_revision: 'silent (revision)',
}

/** DEBUG_CONSOLE only: every check with its message and the classifier's full result. */
export function DebugChecks({ checks }: { checks: DebugCheck[] }) {
  return (
    <section className="panel debug-checks">
      <h3>Checks (debug)</h3>
      {checks.length === 0 ? (
        <p className="muted">No messages checked yet.</p>
      ) : (
        <table className="list">
          <thead>
            <tr>
              <th>Time</th>
              <th>Room · author</th>
              <th>Message</th>
              <th>Result</th>
              <th>Confidence</th>
              <th>Took</th>
              <th>Author did</th>
            </tr>
          </thead>
          <tbody>
            {checks.map((c, i) => (
              <tr key={i} className={`outcome-${c.outcome}`}>
                <td className="muted">{new Date(c.at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}</td>
                <td>
                  Room {c.room_label} · {c.condition === 'arm_b' ? 'B' : c.condition === 'arm_a' ? 'A' : c.condition} · {c.pseudonym}
                  {c.check_number === 2 && <span className="muted"> (revision)</span>}
                </td>
                <td className="debug-text">
                  {c.text}
                  {c.explanation && (
                    <div className="muted">
                      <em>{c.explanation}</em>
                      <br />→ {c.suggestion ?? `no rewrite (${c.suggestion_status})`}
                    </div>
                  )}
                </td>
                <td>
                  <strong>{OUTCOME_LABEL[c.outcome] ?? c.outcome}</strong>
                  {c.route && (
                    <div className="muted">
                      {c.route} · {c.move} · {c.line_id}
                    </div>
                  )}
                  {c.fail_reason && <div className="warn">{c.fail_reason}</div>}
                </td>
                <td>{c.confidence != null ? `${c.confidence.toFixed(2)} / ${c.threshold.toFixed(2)}` : '—'}</td>
                <td>
                  {(c.latency_ms / 1000).toFixed(2)}s
                  <div className="muted">
                    {c.context_sent} ctx{c.prompt_tokens != null && ` · ${c.prompt_tokens} tok`}
                    {c.generation_ms != null && ` · +${(c.generation_ms / 1000).toFixed(2)}s B`}
                  </div>
                </td>
                <td>
                  {c.author_action?.replace(/_/g, ' ') ?? '—'}
                  {c.contested && <div className="warn">disputed</div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
