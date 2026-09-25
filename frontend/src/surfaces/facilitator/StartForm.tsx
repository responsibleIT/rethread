import { useState } from 'react'
import type { ConsoleState, StartRequest, Topic } from '../../shared/api/types'

type Props = {
  topics: Topic[]
  headcount: number
  proposedPairs: number
  maxPairs: number
  minHeadcount: number
  /** From the server's DEFAULT_* settings; the facilitator can change each one here. */
  defaults: ConsoleState['round_defaults']
  onStart: (body: StartRequest) => Promise<void>
}

/** The settings a facilitator may change per session. Threshold and model are not here. */
export function StartForm({ topics, headcount, proposedPairs, maxPairs, minHeadcount, defaults, onStart }: Props) {
  const [topicId, setTopicId] = useState(topics[0]?.id ?? 0)
  const [pairs, setPairs] = useState<number | null>(null) // null: follow the proposal.
  const [charCap, setCharCap] = useState(defaults.char_cap)
  const [messages, setMessages] = useState(defaults.messages_per_person)
  const [minutes, setMinutes] = useState(defaults.round_minutes)
  const [busy, setBusy] = useState(false)

  // Never more pairs than the headcount allows: every room keeps at least two people.
  const effectivePairs = Math.max(1, Math.min(pairs ?? proposedPairs, maxPairs || 1))
  const enough = headcount >= minHeadcount
  const roomSize = enough ? headcount / (2 * effectivePairs) : 0
  const topic = topics.find((t) => t.id === topicId)

  return (
    <form
      className="panel start-form"
      onSubmit={async (e) => {
        e.preventDefault()
        setBusy(true)
        await onStart({
          topic_id: topicId,
          pairs: effectivePairs,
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
          Pairs <span className="muted">(proposed {proposedPairs}, at most {maxPairs || 1})</span>
          <input type="number" min={1} max={maxPairs || 1} value={effectivePairs} onChange={(e) => setPairs(Number(e.target.value))} />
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
        <p className="muted">
          {effectivePairs * 2} rooms of about {Math.round(roomSize * 10) / 10} people.
        </p>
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
