import { useState } from 'react'
import type { ConsoleState, StartRequest, Topic } from '../../shared/api/types'

type Props = {
  topics: Topic[]
  headcount: number
  proposedRooms: number
  minRooms: number
  maxRooms: number
  minHeadcount: number
  /** From the server's DEFAULT_* settings; the facilitator can change each one here. */
  defaults: ConsoleState['round_defaults']
  onStart: (body: StartRequest) => Promise<void>
}

/** The settings a facilitator may change per session. Threshold and model are not here. */
type Arm = 'arm_a' | 'arm_b'
const alternate = (i: number): Arm => (i % 2 === 0 ? 'arm_a' : 'arm_b')

export function StartForm({ topics, headcount, proposedRooms, minRooms, maxRooms, minHeadcount, defaults, onStart }: Props) {
  const [topicId, setTopicId] = useState(topics[0]?.id ?? 0)
  // Rooms follow the proposal until the facilitator sets a number; each room's arm is theirs
  // to choose, alternating A and B until they change one.
  const [roomCount, setRoomCount] = useState<number | null>(null)
  const [chosen, setChosen] = useState<Record<number, Arm>>({})
  const [charCap, setCharCap] = useState(defaults.char_cap)
  const [messages, setMessages] = useState(defaults.messages_per_person)
  const [minutes, setMinutes] = useState(defaults.round_minutes)
  const [busy, setBusy] = useState(false)

  // Every room keeps two to five people, so the number of rooms stays within these bounds.
  const low = Math.max(1, minRooms)
  const high = Math.max(low, maxRooms)
  const rooms = Math.min(high, Math.max(low, roomCount ?? proposedRooms))
  const arms: Arm[] = Array.from({ length: rooms }, (_, i) => chosen[i] ?? alternate(i))
  const enough = headcount >= minHeadcount
  const roomSize = enough ? headcount / rooms : 0
  const topic = topics.find((t) => t.id === topicId)

  return (
    <form
      className="panel start-form"
      onSubmit={async (e) => {
        e.preventDefault()
        setBusy(true)
        await onStart({
          topic_id: topicId,
          arms,
          char_cap: charCap,
          messages_per_person: messages,
          round_seconds: Math.round(minutes * 60),
        })
        setBusy(false)
      }}
    >
      <label>
        Topic
        <select value={topicId} onChange={(e) => setTopicId(Number(e.target.value))}>
          {topics.map((t) => (
            <option key={t.id} value={t.id}>
              {t.title}
            </option>
          ))}
        </select>
      </label>
      {topic?.notes && <p className="muted">Last time: {topic.notes}</p>}
      <div className="fields">
        <label>
          Rooms{' '}
          <span className="muted">
            ({low === high ? `${low}` : `${low} to ${high}`}, so each has 2 to 5 people)
          </span>
          <input type="number" min={low} max={high} value={rooms} onChange={(e) => setRoomCount(Number(e.target.value))} />
        </label>
        <label>
          Character cap
          <input type="number" min={40} value={charCap} onChange={(e) => setCharCap(Number(e.target.value))} />
        </label>
        <label>
          Messages per person
          <input type="number" min={1} value={messages} onChange={(e) => setMessages(Number(e.target.value))} />
        </label>
        <label>
          Round length (min)
          <input type="number" min={0.5} step={0.5} value={minutes} onChange={(e) => setMinutes(Number(e.target.value))} />
        </label>
      </div>
      {enough && (
        <div className="room-arms">
          <p className="muted">
            {rooms} {rooms === 1 ? 'room' : 'rooms'} of about {Math.round(roomSize * 10) / 10} people.
            Choose how the tool speaks in each:
          </p>
          <ul>
            {arms.map((arm, i) => (
              <li key={i}>
                <span>Room {i + 1}</span>
                <span className="segmented" role="radiogroup" aria-label={`Room ${i + 1}`}>
                  {(['arm_a', 'arm_b'] as const).map((option) => (
                    <button
                      key={option}
                      type="button"
                      role="radio"
                      aria-checked={arm === option}
                      className={arm === option ? 'on' : undefined}
                      onClick={() => setChosen((c) => ({ ...c, [i]: option }))}
                    >
                      {option === 'arm_a' ? 'A · plain' : 'B · conversational'}
                    </button>
                  ))}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <button className="primary" type="submit" disabled={busy || !enough}>
        Start with {headcount} people
      </button>
      {!enough && (
        <p className="muted">
          At least {minHeadcount} people are needed, so that each of the two rooms has two.
        </p>
      )}
    </form>
  )
}
