import { useEffect, useState } from 'react'
import { ApiError, request } from '../../shared/api/http'
import type { Joined, JoinInfo } from '../../shared/api/types'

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

  return (
    <main className="consent">
      <h1>Before you join</h1>
      <p>
        You are about to take part in a short group discussion. A computer program reads each
        message before it is sent and may say something to you about it.
      </p>
      <p>
        {/* Wording from the two-arms brief (2026-09-25); the full letter says the same. */}
        <strong>Every group gets suggestions, but not the same kind.</strong> One version says
        very little. The other explains itself and may offer a rewritten version of your
        message. You can always send what you wrote.
      </p>
      <p>
        The program is often wrong: about one time in four when it speaks. You can tell it so.
      </p>
      <p>
        You get a made-up name for this session. We do not ask who you are.
      </p>
      <p className="storage-line">
        {info.stores_messages
          ? 'This is a development session: your messages will be kept.'
          : 'Nothing you write is kept. Messages disappear when the round ends.'}
      </p>
      <label className="check">
        <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
        I have read this and want to take part.
      </label>
      <button className="primary block" disabled={!agreed || busy} onClick={join}>
        Start
      </button>
    </main>
  )
}
