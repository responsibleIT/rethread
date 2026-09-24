import { useEffect, useRef } from 'react'
import type { MessageView, TopicView } from '../../shared/api/types'
import { mentions, splitMentions } from './mentions'

type Props = {
  messages: MessageView[]
  pending: { client_id: string; text: string } | null
  me: string
  members: string[]
  topic: TopicView | null
}

export function Thread({ messages, pending, me, members, topic }: Props) {
  const endRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'end' })
  }, [messages.length, pending])

  return (
    <ol className="thread">
      {topic && (
        // The session's opening, not a message: not checked, not counted, not recorded.
        <li className="topic-opening">
          <span className="author">Topic</span>
          <p className="topic-proposition">{topic.proposition}</p>
          {topic.context && <p className="topic-context">{topic.context}</p>}
        </li>
      )}
      {messages.map((m) => {
        const mine = m.pseudonym === me
        const forMe = !mine && mentions(m.text, members, me)
        return (
          <li key={m.client_id} className={`message${mine ? ' mine' : ''}${forMe ? ' for-me' : ''}`}>
            <span className="author">
              {m.pseudonym}
              {forMe && ' · to you'}
            </span>
            <p>
              <MessageText text={m.text} members={members} me={me} />
            </p>
          </li>
        )
      })}
      {pending && (
        // Greyed out while the check runs, so it reads as delivery rather than judgement.
        <li className="message mine pending" aria-busy="true">
          <span className="author">{me}</span>
          <p>
            <MessageText text={pending.text} members={members} me={me} />
          </p>
        </li>
      )}
      <div ref={endRef} />
    </ol>
  )
}

function MessageText({ text, members, me }: { text: string; members: string[]; me: string }) {
  return (
    <>
      {splitMentions(text, members).map((segment, i) =>
        segment.mention ? (
          <span key={i} className={segment.mention === me ? 'mention me' : 'mention'}>
            {segment.text}
          </span>
        ) : (
          segment.text
        ),
      )}
    </>
  )
}
