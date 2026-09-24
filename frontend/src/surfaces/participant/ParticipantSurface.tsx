import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { load, save } from '../../shared/storage'
import { Consent } from './Consent'
import { Room } from './Room'
import './participant.css'

/** The participant phone: join, consent, lobby, round, reveal. Never authenticates. */
export default function ParticipantSurface() {
  const code = (useParams().code ?? '').toUpperCase()
  const key = `rethread.participant.${code}`
  const [token, setToken] = useState(() => load(key))

  const forget = () => {
    save(key, null)
    setToken(null)
  }

  return (
    <div className="participant">
      {token ? (
        <Room token={token} onRejected={forget} />
      ) : (
        <Consent
          code={code}
          onJoined={(t) => {
            save(key, t)
            setToken(t)
          }}
        />
      )}
    </div>
  )
}
