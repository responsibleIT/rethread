import { useCallback, useEffect, useState } from 'react'
import type { Topic, TopicIn } from '../../shared/api/types'
import { useStaff } from './staffApi'

const EMPTY: TopicIn = { title: '', proposition: '', context: '', notes: '' }

/** The topic library: propositions, neutral context, and notes from the last time used. */
export function TopicsPage() {
  const api = useStaff()
  const [topics, setTopics] = useState<Topic[]>([])
  const [editing, setEditing] = useState<{ id: number | null; topic: TopicIn } | null>(null)
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(() => {
    api.topics().then(setTopics).catch((e: Error) => setError(e.message))
  }, [api])
  useEffect(reload, [reload])

  const save = async () => {
    if (!editing) return
    try {
      if (editing.id === null) await api.createTopic(editing.topic)
      else await api.updateTopic(editing.id, editing.topic)
      setEditing(null)
      reload()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save.')
    }
  }

  const remove = async (topic: Topic) => {
    if (!confirm(`Delete "${topic.title}"?`)) return
    await api.deleteTopic(topic.id).catch((e: Error) => setError(e.message))
    reload()
  }

  const field = (key: keyof TopicIn) => ({
    value: editing?.topic[key] ?? '',
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setEditing((cur) => cur && { ...cur, topic: { ...cur.topic, [key]: e.target.value } }),
  })

  return (
    <>
      <div className="page-title">
        <h1>Topic library</h1>
        <button className="primary" onClick={() => setEditing({ id: null, topic: EMPTY })}>
          New topic
        </button>
      </div>
      {error && <p className="error">{error}</p>}

      {editing && (
        <form
          className="panel topic-form"
          onSubmit={(e) => {
            e.preventDefault()
            save()
          }}
        >
          <label>
            Title
            <input required {...field('title')} />
          </label>
          <label>
            Proposition <span className="muted">(what participants argue about)</span>
            <input required {...field('proposition')} />
          </label>
          <label>
            Context <span className="muted">(a short, neutral paragraph)</span>
            <textarea rows={4} {...field('context')} />
          </label>
          <label>
            Notes <span className="muted">(for facilitators: how it went last time)</span>
            <textarea rows={3} {...field('notes')} />
          </label>
          <div className="row">
            <button className="primary" type="submit">
              Save
            </button>
            <button type="button" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </form>
      )}

      <ul className="topic-list">
        {topics.map((t) => (
          <li key={t.id} className="panel">
            <div className="row spread">
              <strong>{t.title}</strong>
              <span className="row">
                <button onClick={() => setEditing({ id: t.id, topic: { title: t.title, proposition: t.proposition, context: t.context, notes: t.notes } })}>Edit</button>
                <button onClick={() => remove(t)}>Delete</button>
              </span>
            </div>
            <p>{t.proposition}</p>
            {t.notes && <p className="muted">Last time: {t.notes}</p>}
          </li>
        ))}
      </ul>
    </>
  )
}
