import type { PersonalReveal } from '../../shared/api/types'

/** This person's own figures, on their own phone only. Never compared with anyone. */
export function PersonalRevealView({ reveal }: { reveal: PersonalReveal }) {
  const times = (n: number) => `${n} ${n === 1 ? 'time' : 'times'}`
  const armB = reveal.arm === 'arm_b'
  return (
    <main className="reveal">
      <h1>The round is over</h1>
      <p>
        You posted {reveal.posted} {reveal.posted === 1 ? 'message' : 'messages'}.
      </p>
      <p className="big">The tool spoke to you {times(reveal.flagged)}.</p>
      {reveal.flagged > 0 && (
        <>
          <p>
            {reveal.flagged_person} about the person, {reveal.flagged_argument} about how the point
            was made, {reveal.flagged_unsupported} about something missing.
          </p>
          <ul>
            <li>You sent it as is {times(reveal.send_as_is)}.</li>
            {armB && <li>You used its suggested version {times(reveal.accepted)}.</li>}
            <li>You rewrote it yourself {times(reveal.revised)}.</li>
            <li>You chose not to send {times(reveal.dont_send)}.</li>
            {reveal.contested > 0 && <li>You told it it was wrong {times(reveal.contested)}.</li>}
          </ul>
        </>
      )}
      <p className="muted">
        {armB
          ? 'In your group the tool explained itself and offered to rewrite your message. In the other group it only showed a short line and never suggested wording.'
          : 'In your group the tool only showed a short line and never suggested wording. In the other group it explained itself and offered to rewrite messages.'}
      </p>
      <p className="muted">These numbers are yours alone. They are shown only on this phone.</p>
    </main>
  )
}
