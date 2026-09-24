import type { PersonalReveal } from '../../shared/api/types'

/** This person's own figures, on their own phone only. Never compared with anyone. */
export function PersonalRevealView({ reveal }: { reveal: PersonalReveal }) {
  const times = (n: number) => `${n} ${n === 1 ? 'time' : 'times'}`
  return (
    <main className="reveal">
      <h1>The round is over</h1>
      <p>
        You posted {reveal.posted} {reveal.posted === 1 ? 'message' : 'messages'}.
      </p>
      {reveal.moderated ? (
        <>
          <p className="big">The tool spoke to you {times(reveal.flagged)}.</p>
          {reveal.flagged > 0 && (
            <ul>
              <li>You sent it as is {times(reveal.send_as_is)}.</li>
              <li>You revised {times(reveal.revised)}.</li>
              <li>You chose not to send {times(reveal.dont_send)}.</li>
              {reveal.contested > 0 && <li>You told it it was wrong {times(reveal.contested)}.</li>}
            </ul>
          )}
        </>
      ) : (
        <>
          <p className="big">The tool would have spoken to you {times(reveal.flagged)}.</p>
          <p className="muted">
            In your group it read every message but stayed silent. In other groups, it spoke.
          </p>
        </>
      )}
      <p className="muted">These numbers are yours alone. They are shown only on this phone.</p>
    </main>
  )
}
