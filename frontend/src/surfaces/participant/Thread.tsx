import { useEffect, useRef } from 'react'
import type { MessageView, NoticeView, TopicView } from '../../shared/api/types'
import { timeAgo } from '../../shared/format'
import { useNow } from '../../shared/useNow'
import { mentions, splitMentions } from './mentions'

type Props = {
  messages: MessageView[]
  pending: { client_id: string; text: string } | null
  me: string
  members: string[]
  topic: TopicView | null
  notices: NoticeView[]
}

const NOTICE_TEXT: Record<NoticeView['kind'], string> = {
  joined: 'joined the room',
  left: 'left',
  back: 'is back',
}

type Item = { at: string; message: MessageView } | { at: string; notice: NoticeView }

export function Thread({ messages, pending, me, members, topic, notices }: Props) {
  const endRef = useRef<HTMLDivElement>(null)
  // Coarse on purpose: a timestamp ticking every second makes a quiet thread feel busy.
  const now = useNow(30_000)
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
      {timeline(messages, notices).map((item, i) => {
        if ('notice' in item) {
          const n = item.notice
          return (
            <li key={`notice-${i}`} className="presence-notice">
              {n.pseudonym === me ? 'You' : n.pseudonym} {n.pseudonym === me && n.kind === 'back' ? 'are back' : NOTICE_TEXT[n.kind]}
            </li>
          )
        }
        const m = item.message
        const mine = m.pseudonym === me
        const forMe = !mine && mentions(m.text, members, me)
        return (
          <li key={m.client_id} className={`message${mine ? ' mine' : ''}${forMe ? ' for-me' : ''}`}>
            <span className="author">
              {m.pseudonym}
              {forMe && ' · to you'}
              <time dateTime={m.posted_at}> · {timeAgo(m.posted_at, now)}</time>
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
          <span className="author">
            {me}
            <span> · sending…</span>
          </span>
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

/** Messages and presence lines in time order. Messages keep their server order on ties. */
function timeline(messages: MessageView[], notices: NoticeView[]): Item[] {
  const items: Item[] = [
    ...messages.map((message) => ({ at: message.posted_at, message })),
    ...notices.map((notice) => ({ at: notice.at, notice })),
  ]
  return items.sort((a, b) => Date.parse(a.at) - Date.parse(b.at))
}
