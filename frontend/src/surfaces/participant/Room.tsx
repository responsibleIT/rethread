import { useEffect, useState } from 'react'
import { formatClock } from '../../shared/format'
import { ConnectionBanner } from '../../shared/ui/ConnectionBanner'
import { Card } from './Card'
import { Composer } from './Composer'
import { PersonalRevealView } from './PersonalRevealView'
import { RoomMembers } from './RoomMembers'
import { Thread } from './Thread'
import { TypingLine } from './TypingLine'
import { useKeyboardInset } from './useKeyboardInset'
import { useRoom } from './useRoom'

type Props = { token: string; onRejected: () => void }

export function Room({ token, onRejected }: Props) {
  useKeyboardInset()
  const { view, status, sendMessage, decide, contest, dismissNotice, setTyping } = useRoom(token)
  // The draft lives here, above the socket, so it survives a dropped connection.
  const [draft, setDraft] = useState('')

  useEffect(() => {
    if (status === 'rejected') onRejected()
  }, [status, onRejected])

  const snapshot = view.snapshot
  if (!snapshot) return <main className="centered"><p className="muted">Connecting…</p></main>

  if (snapshot.phase === 'lobby') {
    return (
      <main className="centered lobby">
        <ConnectionBanner status={status} />
        <p className="muted">For this session you are</p>
        <p className="pseudonym">{snapshot.pseudonym}</p>
        <p className="muted">Waiting for the facilitator to start.</p>
        <p className="lobby-count">
          {snapshot.headcount} {snapshot.headcount === 1 ? 'person is' : 'people are'} here
        </p>
      </main>
    )
  }

  if (snapshot.phase === 'ended' || view.reveal) {
    return view.reveal ? <PersonalRevealView reveal={view.reveal} /> : null
  }

  const locked = Boolean(view.pending || view.card) || view.budget <= 0 || view.remaining <= 0

  // Tapping a name in the room panel addresses them in the draft.
  const addMention = (name: string) =>
    setDraft((d) => {
      const next = `${d}${d && !d.endsWith(' ') ? ' ' : ''}@${name} `
      return next.length <= snapshot.char_cap ? next : d
    })

  return (
    <div className="room">
      <ConnectionBanner status={status} />
      <header className="room-header">
        <div className="proposition">{snapshot.topic?.proposition}</div>
        <div className="room-meta">
          <RoomMembers members={snapshot.members} away={snapshot.away} me={snapshot.pseudonym} onMention={addMention} />
          <span className="room-side">
            {snapshot.room_label && <span className="room-tag">Room {snapshot.room_label}</span>}
            <span className="clock">{formatClock(view.remaining)}</span>
          </span>
        </div>
      </header>
      <Thread messages={view.messages} pending={view.pending} me={snapshot.pseudonym} members={snapshot.members} topic={snapshot.topic ?? null} notices={view.notices} />
      {view.notice && (
        <button className="notice" onClick={dismissNotice}>
          {view.notice}
        </button>
      )}
      <TypingLine typing={view.typing} me={snapshot.pseudonym} />
      <Composer
        draft={draft}
        onTyping={setTyping}
        onDraft={setDraft}
        charCap={snapshot.char_cap}
        budget={view.budget}
        locked={locked}
        members={snapshot.members}
        me={snapshot.pseudonym}
        onSend={() => {
          const text = draft.trim()
          if (!text) return
          sendMessage(text)
          setDraft('')
        }}
      />
      {view.card && <Card key={view.card.client_id} card={view.card} charCap={snapshot.char_cap} onDecide={decide} onContest={contest} />}
    </div>
  )
}
