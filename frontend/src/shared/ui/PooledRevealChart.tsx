import type { ConditionTotals, PooledReveal } from '../api/types'
import './pooled-reveal-chart.css'

/** Short names for the projector. Sessions from before the two arms keep their old pair. */
const ARM_NAME: Record<string, string> = {
  arm_a: 'Plain',
  arm_b: 'Conversational',
  moderated: 'Tool speaking',
  unmoderated: 'Tool silent',
}

const ARM_HINT: Record<string, string> = {
  arm_a: 'a short fixed line',
  arm_b: 'explains and offers a rewrite',
}

type Measure = { label: string; value: (t: ConditionTotals) => number; only?: string; total?: boolean }

// Counts, not shares: the total row first, so the bars below show the order of magnitude.
// Every row in a half counts the same thing: flags on the left, cards on the right.
const FLAGGED: Measure[] = [
  { label: 'Flagged in all', value: (t) => t.wanted_to_speak, total: true },
  { label: 'About the person', value: (t) => t.wanted_person },
  { label: 'About how the point was made', value: (t) => t.wanted_argument },
  { label: 'About something missing', value: (t) => t.wanted_unsupported },
]

const DID: Measure[] = [
  { label: 'Cards shown', value: (t) => t.shown, total: true },
  { label: 'Sent as is', value: (t) => t.send_as_is },
  { label: 'Sent the suggested version', value: (t) => t.accepted, only: 'arm_b' },
  { label: 'Rewrote it', value: (t) => t.revised },
  { label: 'Did not send', value: (t) => t.dont_send },
]

/**
 * The wrap-up on the room screen: two questions, one bar per arm, coloured by arm and
 * labelled with its count. Each half has its own scale, set by its total row. Pooled by
 * arm, never by room. The console keeps the full table.
 */
export function PooledRevealChart({ reveal }: { reveal: PooledReveal }) {
  const all = Object.keys(reveal.conditions)
  const totals = (arm: string) => reveal.conditions[arm]!
  // An arm nobody wrote in is left out; colour still follows the arm, never its position.
  const arms = all.filter((arm) => totals(arm).messages > 0)
  const colour = (arm: string) => `arm-${all.indexOf(arm)}`
  const messages = all.reduce((sum, arm) => sum + totals(arm).messages, 0)

  // Within each half, an arm with nothing to count there (no flags, no cards) is left out too.
  const measure = (list: Measure[]) => {
    const total = list.find((m) => m.total)!
    const present = arms.filter((arm) => total.value(totals(arm)) > 0)
    return list
      .filter((m) => present.length && (!m.only || present.includes(m.only)))
      .map((m) => ({
        ...m,
        bars: present.map((arm) => ({
          arm,
          value: m.only && m.only !== arm ? null : m.value(totals(arm)),
        })),
      }))
  }
  const scale = (groups: ReturnType<typeof measure>) =>
    Math.max(1, ...groups.flatMap((g) => g.bars.map((b) => b.value ?? 0)))

  const flagged = measure(FLAGGED)
  const did = measure(DID)

  if (messages === 0) {
    return (
      <div className="reveal-chart">
        <p className="reveal-sub">No messages were sent this round.</p>
      </div>
    )
  }

  return (
    <div className="reveal-chart">
      <div className="reveal-top">
      <p className="reveal-total">
        <strong>{messages}</strong> {messages === 1 ? 'message' : 'messages'} in total
      </p>
      <ul className="reveal-legend">
        {arms.map((arm) => (
          <li key={arm}>
            <span className={`swatch ${colour(arm)}`} />
            <strong>{ARM_NAME[arm] ?? arm}</strong>
            {ARM_HINT[arm] && <span className="hint"> · {ARM_HINT[arm]}</span>}
            <span className="hint">
              {' '}
              · {totals(arm).messages} {totals(arm).messages === 1 ? 'message' : 'messages'}
            </span>
          </li>
        ))}
      </ul>
      </div>

      <div className="reveal-sections">
      <section>
        <h2>What the tool flagged</h2>
        {flagged.length ? (
          flagged.map((m) => <Group key={m.label} {...m} colour={colour} max={scale(flagged)} />)
        ) : (
          <p className="reveal-sub">Nothing was flagged this round.</p>
        )}
      </section>

      <section>
        <h2>What people did with a card</h2>
        {did.length ? (
          did.map((m) => <Group key={m.label} {...m} colour={colour} max={scale(did)} />)
        ) : (
          <p className="reveal-sub">No cards were shown this round.</p>
        )}
      </section>
      </div>

      <p className="reveal-note">
        The tool is often wrong. These are prompts for discussion, not scores.
      </p>
    </div>
  )
}

function Group({
  label,
  bars,
  colour,
  max,
  total,
}: {
  label: string
  bars: { arm: string; value: number | null }[]
  colour: (arm: string) => string
  max: number
  total?: boolean
}) {
  return (
    <div className={total ? 'reveal-group total' : 'reveal-group'}>
      <div className="reveal-label">{label}</div>
      <div className="reveal-bars">
        {bars.map(({ arm, value }) => (
          <div key={arm} className="reveal-row">
            {value === null ? (
              <span className="reveal-value muted">—</span>
            ) : (
              <>
                <span
                  className={`reveal-bar ${colour(arm)}`}
                  style={{ width: `${(value / max) * 100}%` }}
                  role="img"
                  aria-label={`${ARM_NAME[arm] ?? arm}: ${value}`}
                />
                <span className="reveal-value">{value}</span>
              </>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
