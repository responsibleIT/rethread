import type { CardView } from '../../shared/api/types'
import { humanizeMove } from '../../shared/format'
import { moveLink } from './moveLinks'

type Props = { card: CardView; contested: boolean; onContest: () => void; onBack: () => void }

/**
 * What the tool claimed, to the one author who asked. The only place a move is named, and
 * the confidence never appears without its caveat.
 */
export function DisagreePanel({ card, contested, onContest, onBack }: Props) {
  const link = moveLink(card.move)
  return (
    <div className="disagree">
      <h2>What the tool claimed</h2>
      <dl>
        <dt>It reacted to</dt>
        <dd>
          <mark>{card.span}</mark>
        </dd>
        <dt>It judged this to be aimed at</dt>
        <dd>{card.route === 'person' ? 'the person' : 'the argument'}</dd>
        <dt>The move it thought it saw</dt>
        <dd>
          {link ? (
            // A new tab keeps the chat open; noreferrer keeps the session code out of the request.
            <a href={link} target="_blank" rel="noopener noreferrer">
              {humanizeMove(card.move)} ↗
            </a>
          ) : (
            humanizeMove(card.move)
          )}
        </dd>
        <dt>How sure it said it was</dt>
        <dd>
          {card.confidence.toFixed(2)} (it speaks above {card.threshold.toFixed(2)})
        </dd>
      </dl>
      <p className="caveat">
        That number is the tool's own guess about itself, not a measurement. About one flag in
        four is wrong.
      </p>
      {contested ? (
        <p>Your disagreement is recorded. It does not change what happens to your message.</p>
      ) : (
        <button onClick={onContest}>This flag is wrong</button>
      )}
      <button className="link" onClick={onBack}>
        Back
      </button>
    </div>
  )
}
