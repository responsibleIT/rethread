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
const SPOKE: Measure[] = [
  { label: 'Messages sent', value: (t) => t.messages, total: true },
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
 * labelled with its count. Each half has its own scale, set by its total row. Pooled by arm, never by room. The console keeps the full table.
 */
export function PooledRevealChart({ reveal }: { reveal: PooledReveal }) {
  const all = Object.keys(reveal.conditions)
  const totals = (arm: string) => reveal.conditions[arm]!
  // An arm nobody wrote in is left out; colour still follows the arm, never its position.
  const arms = all.filter((arm) => totals(arm).messages > 0)
  const colour = (arm: string) => `arm-${all.indexOf(arm)}`
  const messages = all.reduce((sum, arm) => sum + totals(arm).messages, 0)

  const measure = (list: Measure[]) =>
    list
      .filter((m) => !m.only || arms.includes(m.only))
      .map((m) => ({
        ...m,
        bars: arms.map((arm) => ({
          arm,
          value: m.only && m.only !== arm ? null : m.value(totals(arm)),
        })),
      }))
  const scale = (groups: ReturnType<typeof measure>) =>
    Math.max(1, ...groups.flatMap((g) => g.bars.map((b) => b.value ?? 0)))

  const spoke = measure(SPOKE)
  const did = measure(DID)
  const anyCards = arms.some((arm) => totals(arm).shown > 0)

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
          </li>
        ))}
      </ul>
      </div>

      <div className="reveal-sections">
      <section>
        <h2>How often the tool spoke up</h2>
        {spoke.map((m) => (
          <Group key={m.label} {...m} colour={colour} max={scale(spoke)} />
        ))}
      </section>

      <section>
        <h2>What people did with a card</h2>
        {anyCards ? (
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
