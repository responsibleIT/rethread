import { useState } from 'react'
import type { CardView } from '../../shared/api/types'
import { DisagreePanel } from './DisagreePanel'

type Decide = (action: 'send_as_is' | 'revise' | 'dont_send', revised?: string) => void
type Props = { card: CardView; charCap: number; onDecide: Decide; onContest: () => void }

/**
 * The card. Shown only on the author's own phone. Describes the move, never names it.
 * Send as is is always offered, always works, and is the easy button.
 */
export function Card({ card, charCap, onDecide, onContest }: Props) {
  const [mode, setMode] = useState<'card' | 'revise' | 'disagree'>('card')
  const [revision, setRevision] = useState(card.text)
  const [contested, setContested] = useState(false)
  const person = card.route === 'person'

  return (
    <div className="sheet-backdrop">
      <section className="sheet" role="dialog" aria-modal="true" aria-label="Before you send">
        {mode === 'disagree' ? (
          <DisagreePanel
            card={card}
            contested={contested}
            onContest={() => {
              onContest()
              setContested(true)
            }}
            onBack={() => setMode('card')}
          />
        ) : (
          <>
            {mode === 'card' && <MarkedText text={card.text} span={card.span} />}
            {/* On the argument route, the question stays in view while the author rewrites. */}
            {(mode === 'card' || !person) && (
              <div className="card-copy">
                {card.headline && <strong>{card.headline}</strong>}
                <p>{card.body}</p>
              </div>
            )}

            {mode === 'card' ? (
              <div className="actions">
                <button className="primary" onClick={() => onDecide('send_as_is')}>
                  Send as is
                </button>
                <button onClick={() => setMode('revise')}>{person ? 'Rewrite it myself' : 'Revise'}</button>
                <button onClick={() => onDecide('dont_send')}>Don't send</button>
              </div>
            ) : (
              <>
                <textarea
                  autoFocus
                  value={revision}
                  maxLength={charCap}
                  rows={4}
                  onChange={(e) => setRevision(e.target.value)}
                />
                <div className="actions">
                  <button className="primary" disabled={!revision.trim()} onClick={() => onDecide('revise', revision.trim())}>
                    Send revision
                  </button>
                  <button onClick={() => onDecide('send_as_is')}>Send original as is</button>
                  <button onClick={() => onDecide('dont_send')}>Don't send</button>
                </div>
              </>
            )}

            <button className="link" onClick={() => setMode('disagree')}>
              I disagree with this
            </button>
          </>
        )}
      </section>
    </div>
  )
}

function MarkedText({ text, span }: { text: string; span: string }) {
  const at = span ? text.indexOf(span) : -1
  if (at < 0) return <blockquote className="own-text">{text}</blockquote>
  return (
    <blockquote className="own-text">
      {text.slice(0, at)}
      <mark>{span}</mark>
      {text.slice(at + span.length)}
    </blockquote>
  )
}
