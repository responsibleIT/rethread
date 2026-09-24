import { useState } from 'react'

type Props = { members: string[]; me: string; onMention: (name: string) => void }

/**
 * Who is in this room: names only. No activity, no counts per person, nothing that invites
 * comparing people. Collapsed by default so the thread keeps the screen.
 */
export function RoomMembers({ members, me, onMention }: Props) {
  const [open, setOpen] = useState(false)
  const others = members.filter((m) => m !== me)

  return (
    <div className="members">
      <button className="members-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        You are <strong>{me}</strong> · {members.length} in this room {open ? '▴' : '▾'}
      </button>
      {open && (
        <ul className="members-list">
          {others.map((name) => (
            <li key={name}>
              <button onClick={() => onMention(name)} title={`Address ${name}`}>
                @{name}
              </button>
            </li>
          ))}
          {others.length === 0 && <li className="muted">Nobody else yet.</li>}
        </ul>
      )}
    </div>
  )
}
