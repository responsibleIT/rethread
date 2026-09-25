import type { ConditionTotals, PooledReveal } from '../api/types'
import './pooled-reveal.css'

/** Column titles. Sessions from before the two arms keep their old pair. */
const CONDITION_LABEL: Record<string, string> = {
  arm_a: 'Plain (short line, no rewrite)',
  arm_b: 'Conversational (explains, offers a rewrite)',
  moderated: 'With the tool speaking',
  unmoderated: 'With the tool silent',
}

type Row = { label: string; value: (t: ConditionTotals) => number; only?: string }

const ROWS: Row[] = [
  { label: 'Messages sent', value: (t) => t.messages },
  { label: 'Times the tool wanted to say something', value: (t) => t.wanted_to_speak },
  { label: '…about the person', value: (t) => t.wanted_person },
  { label: '…about how the point was made', value: (t) => t.wanted_argument },
  { label: '…about something missing', value: (t) => t.wanted_unsupported },
  { label: 'Cards shown', value: (t) => t.shown },
  { label: '…then sent as is', value: (t) => t.send_as_is },
  { label: '…then sent the suggested version', value: (t) => t.accepted, only: 'arm_b' },
  { label: '…then rewritten by the author', value: (t) => t.revised },
  { label: '…then not sent', value: (t) => t.dont_send },
  { label: 'Flags disputed', value: (t) => t.contested },
]

const RATES: Row[] = [
  { label: '% of checked messages flagged about the person', value: (t) => t.wanted_person },
  { label: '% flagged about how the point was made', value: (t) => t.wanted_argument },
  { label: '% flagged for something missing', value: (t) => t.wanted_unsupported },
]

/** Pooled by condition, never by room. Used on the room screen, in the console and History. */
export function PooledRevealTable({ reveal, detailed = false }: { reveal: PooledReveal; detailed?: boolean }) {
  const conditions = Object.keys(reveal.conditions)
  const arms = conditions.includes('arm_b')
  return (
    <div className="pooled-reveal">
      <table>
        <thead>
          <tr>
            <th />
            {conditions.map((c) => (
              <th key={c}>{CONDITION_LABEL[c] ?? c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.filter((row) => !row.only || conditions.includes(row.only)).map((row) => (
            <tr key={row.label}>
              <th scope="row">{row.label}</th>
              {conditions.map((c) => (
                <td key={c}>{row.only && row.only !== c ? '—' : row.value(reveal.conditions[c]!)}</td>
              ))}
            </tr>
          ))}
          {detailed &&
            // How often each kind of flag comes up, as a share of all messages checked.
            RATES.map((rate) => (
              <tr key={rate.label} className="rate">
                <th scope="row">{rate.label}</th>
                {conditions.map((c) => {
                  const t = reveal.conditions[c]!
                  return <td key={c}>{t.checks ? `${Math.round((100 * rate.value(t)) / t.checks)}%` : '—'}</td>
                })}
              </tr>
            ))}
        </tbody>
      </table>
      {arms && (
        <p className="disclosure">
          In the conversational group the tool wrote its own explanations and offered rewritten
          messages, including about other people. In the plain group it only ever showed a short
          fixed line.
        </p>
      )}
      <p className="disclosure">
        The tool is wrong about one flag in four. These counts are prompts for discussion, not
        measurements of how well anyone argued.
      </p>
    </div>
  )
}
