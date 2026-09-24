import { useState } from 'react'

type Props = { members: string[]; away: string[]; me: string; onMention: (name: string) => void }

/**
 * Who is in this room: names only. No activity, no counts per person, nothing that invites
 * comparing people. Collapsed by default so the thread keeps the screen.
 */
export function RoomMembers({ members, away, me, onMention }: Props) {
  const [open, setOpen] = useState(false)
  const others = members.filter((m) => m !== me)
  const here = members.length - away.length

  return (
    <div className="members">
      <button className="members-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        You are <strong>{me}</strong> · {here} in this room {open ? '▴' : '▾'}
      </button>
      {open && (
        <ul className="members-list">
          {others.map((name) => (
            <li key={name} className={away.includes(name) ? 'away' : undefined}>
              <button onClick={() => onMention(name)} title={`Address ${name}`}>
                @{name}
                {away.includes(name) && ' · left'}
              </button>
            </li>
          ))}
          {others.length === 0 && <li className="muted">Nobody else yet.</li>}
        </ul>
      )}
    </div>
  )
}
