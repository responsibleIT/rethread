import { useState } from 'react'
import type { CardView } from '../../shared/api/types'
import { DisagreePanel } from './DisagreePanel'
import type { CardAction } from './useRoom'

type Decide = (action: CardAction, revised?: string) => void
type Props = { card: CardView; charCap: number; onDecide: Decide; onContest: () => void }

/** What kind of thing the card is about. A category, never a severity: no red, no ranking. */
const SIGNAL_LABEL: Record<CardView['signal'], string> = {
  argument: 'About how the point is made',
  person: 'About the person',
  unsupported: 'Something is missing',
}

/**
 * The card, shown only on the author's own phone. Send as is is always offered, always works,
 * and is the easy button.
 *
 * Arm A says one fixed line and never suggests wording. Arm B leads with its rewrite as the
 * default choice, then explains itself in the model's words and says it may be wrong. Send
 * as is stays on every card, in both arms.
 */
export function Card({ card, charCap, onDecide, onContest }: Props) {
  const [mode, setMode] = useState<'card' | 'revise' | 'disagree'>('card')
  const [revision, setRevision] = useState(card.text)
  const [contested, setContested] = useState(false)
  const person = card.route === 'person'
  // Arm B always explains; it offers a rewrite only when an honest one exists.
  const armB = card.arm === 'arm_b' && card.explanation != null
  const suggestion = armB ? card.suggestion : null

  return (
    <div className="sheet-backdrop">
      <section
        className={`sheet signal-${card.signal}`}
        role="dialog"
        aria-modal="true"
        aria-label="Before you send"
      >
        <span className="signal-label">{SIGNAL_LABEL[card.signal]}</span>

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
            {armB && mode === 'card' && (
              <ThoughtBubble explanation={card.explanation ?? ''} suggestion={suggestion} />
            )}

            {mode === 'card' && <MarkedText text={card.text} span={card.span} />}

            {armB ? null : (
              // Arm A. On the argument route the question stays in view while rewriting.
              (mode === 'card' || !person) && (
                <div className="card-copy">
                  {card.headline && <strong>{card.headline}</strong>}
                  <p>{card.body}</p>
                </div>
              )
            )}

            {mode === 'card' ? (
              <div className="actions">
                {suggestion && (
                  // Arm B's default: its own rewrite first. Send as is is always right below.
                  <button className="primary" onClick={() => onDecide('accept_suggestion')}>
                    Use this version
                  </button>
                )}
                <button className={suggestion ? undefined : 'primary'} onClick={() => onDecide('send_as_is')}>
                  Send as is
                </button>
                <button onClick={() => setMode('revise')}>
                  {armB || person ? 'Rewrite it myself' : 'Revise'}
                </button>
                <button onClick={() => onDecide('dont_send')}>Don't send</button>
              </div>
            ) : (
              <>
                <textarea autoFocus value={revision} maxLength={charCap} rows={4} onChange={(e) => setRevision(e.target.value)} />
                {suggestion && revision === card.text && (
                  // Editing the suggestion counts as the author's own rewrite, not an accept.
                  <button className="link" onClick={() => setRevision(suggestion)}>
                    Start from the suggestion
                  </button>
                )}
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

/**
 * Arm B's card: a thought bubble floating above the author's own message, speaking to them.
 * A small tag keeps the authorship honest: the thought comes from the tool.
 */
function ThoughtBubble({ explanation, suggestion }: { explanation: string; suggestion: string | null }) {
  return (
    <div className="thought" aria-label="A thought from the tool">
      <div className="thought-cloud">
        <span className="thought-tag">a thought from the tool</span>
        <p className="thought-text">{explanation}</p>
        {suggestion && (
          <p className="thought-suggestion">
            <span className="muted">You could say:</span>
            <br />“{suggestion}”
          </p>
        )}
        <p className="thought-fallible">Just a thought. It could be wrong.</p>
      </div>
      <span className="thought-dot big" aria-hidden="true" />
      <span className="thought-dot small" aria-hidden="true" />
    </div>
  )
}
