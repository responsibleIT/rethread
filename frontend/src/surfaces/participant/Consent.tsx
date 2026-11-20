import { useEffect, useState } from 'react'
import { ApiError, request } from '../../shared/api/http'
import type { Joined, JoinInfo } from '../../shared/api/types'
import { Brand } from '../../shared/ui/Brand'

type Props = { code: string; onJoined: (token: string) => void }

export function Consent({ code, onJoined }: Props) {
  const [info, setInfo] = useState<JoinInfo | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [agreed, setAgreed] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    request<JoinInfo>(`/api/join/${code}`)
      .then(setInfo)
      .catch((e: unknown) => setError(e instanceof ApiError && e.status === 404 ? 'No session with this code.' : 'Could not reach the session.'))
  }, [code])

  const join = async () => {
    setBusy(true)
    try {
      const joined = await request<Joined>(`/api/join/${code}`, { method: 'POST', body: { consent: true } })
      onJoined(joined.token)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not join.')
      setBusy(false)
    }
  }

  if (error) return <main className="centered"><p className="error">{error}</p></main>
  if (!info) return <main className="centered"><p className="muted">Loading…</p></main>

  const nothingKept = info.storage_mode === 'nothing'

  // Information letter and consent form v2 (HvA, 2026-10), shortened for a phone. What is kept
  // follows the server's storage setting, so the screen never promises more than is true.
  return (
    <main className="consent">
      <div className="consent-brand">
        <Brand />
      </div>
      <h1>Before you join</h1>
      <p>
        A short group discussion on your phone, part of an HvA workshop on whether software can
        help people disagree better online. A demonstration, not a test of you.
      </p>
      <p>
        <strong>It is a role-play.</strong> Take any position, even one that is not your own.
      </p>

      <h2>Why</h2>
      <p>
        Platforms usually step in after a hostile message is sent. We explore what happens when
        software comments <em>before</em> you send, and leaves the choice to you. Results may be
        published; nothing in them can be traced to you.
      </p>

      <h2>How it works</h2>
      <ul>
        <li>Groups of up to five. One or two rounds of about twelve minutes, then a short talk.</li>
        <li>The app may comment on a message before you send it. Some groups also get a suggested rewrite; some do not.</li>
        <li>
          <strong>It can be wrong.</strong> Send as is, change it, or drop it. Telling us it got
          it wrong helps.
        </li>
        <li>Keep personal details out of the chat: your group reads it.</li>
        <li>
          <strong>Stop any time</strong> by putting the phone down. No reason needed.
        </li>
      </ul>

      <h2>Your data</h2>
      <div className="storage-line">
        {nothingKept ? (
          <p>
            Your messages, made-up name and IP address pass through the app and are{' '}
            <strong>not stored</strong>. Messages and names are deleted when the session ends; the
            IP address is never logged. We never ask who you are.
          </p>
        ) : (
          <p>
            <strong>
              {info.stores_messages
                ? 'In this test session, messages are deleted when the session ends.'
                : 'In this test session, messages are deleted when the session ends.'}
            </strong>{' '}
            Your IP address is never logged. We never ask who you are.
          </p>
        )}
        <p>
          We keep one line per message: whether the app flagged it, how sure it was, and what you
          did next. Nothing that points to you. Kept for ten years; may be published.
        </p>
      </div>

      <details className="contacts">
        <summary>Questions or complaints</summary>
        <p>
          About the research: Marcio Fückner, Responsible IT lab, HvA,{' '}
          <a href="mailto:marcio.fuckner@hva.nl">marcio.fuckner@hva.nl</a>,{' '}
          <a href="tel:+31621155201">06 2115 5201</a>
        </p>
        <p>
          Complaints about the research: Andre Neumann, Head of Research FDMCI, HvA,{' '}
          <a href="mailto:a.neumann@hva.nl">a.neumann@hva.nl</a>
        </p>
        <p>
          Complaints about privacy: the HvA Data Protection Officer,{' '}
          <a href="mailto:functionarisgegevensbescherming@hva.nl">functionarisgegevensbescherming@hva.nl</a>
        </p>
      </details>

      <label className="check">
        <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
        <span>
          I am 18 or older, I have read and understood this, and I agree to take part. I know I can
          stop at any time
          {nothingKept ? ', and that what is kept afterwards records only what the app did.' : '.'}
        </span>
      </label>
      <button className="primary block" disabled={!agreed || busy} onClick={join}>
        Start
      </button>
    </main>
  )
}
