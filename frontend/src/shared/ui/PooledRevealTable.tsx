import type { ConditionTotals, PooledReveal } from '../api/types'
import './pooled-reveal.css'

type Row = { label: string; value: (t: ConditionTotals) => number; moderatedOnly?: boolean }

const ROWS: Row[] = [
  { label: 'Messages sent', value: (t) => t.messages },
  { label: 'Times the tool wanted to say something', value: (t) => t.wanted_to_speak },
  { label: '…aimed at the person', value: (t) => t.wanted_person },
  { label: '…aimed at the argument', value: (t) => t.wanted_argument },
  { label: 'Cards shown', value: (t) => t.shown, moderatedOnly: true },
  { label: '…then sent as is', value: (t) => t.send_as_is, moderatedOnly: true },
  { label: '…then revised', value: (t) => t.revised, moderatedOnly: true },
  { label: '…then not sent', value: (t) => t.dont_send, moderatedOnly: true },
  { label: 'Flags disputed', value: (t) => t.contested, moderatedOnly: true },
]

/** Pooled by condition, never by room. Used on the room screen and in the console. */
export function PooledRevealTable({ reveal }: { reveal: PooledReveal }) {
  return (
    <div className="pooled-reveal">
      <table>
        <thead>
          <tr>
            <th />
            <th>With the tool speaking</th>
            <th>With the tool silent</th>
          </tr>
        </thead>
        <tbody>
          {ROWS.map((row) => (
            <tr key={row.label}>
              <th scope="row">{row.label}</th>
              <td>{row.value(reveal.moderated)}</td>
              <td>{row.moderatedOnly ? '—' : row.value(reveal.unmoderated)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="disclosure">
        The tool is wrong about one flag in four. These counts are prompts for discussion, not
        measurements of how well anyone argued.
      </p>
    </div>
  )
}
