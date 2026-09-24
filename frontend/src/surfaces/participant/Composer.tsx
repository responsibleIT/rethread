import { useRef, useState } from 'react'
import { activeMention } from './mentions'

type Props = {
  draft: string
  onDraft: (text: string) => void
  charCap: number
  budget: number
  locked: boolean
  members: string[]
  me: string
  onSend: () => void
  onTyping: (active: boolean) => void
}

export function Composer({ draft, onDraft, charCap, budget, locked, members, me, onSend, onTyping }: Props) {
  const textarea = useRef<HTMLTextAreaElement>(null)
  const [caret, setCaret] = useState(0)
  const remaining = charCap - draft.length

  const active = activeMention(draft, caret)
  const options = active
    ? members.filter((m) => m !== me && m.toLowerCase().startsWith(active.query.toLowerCase()))
    : []

  const insertMention = (name: string) => {
    if (!active) return
    const next = `${draft.slice(0, active.start)}@${name} ${draft.slice(caret)}`
    if (next.length > charCap) return
    const at = active.start + name.length + 2
    onDraft(next)
    setCaret(at)
    requestAnimationFrame(() => {
      textarea.current?.focus()
      textarea.current?.setSelectionRange(at, at)
    })
  }

  const trackCaret = (e: React.SyntheticEvent<HTMLTextAreaElement>) => setCaret(e.currentTarget.selectionStart)

  return (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault()
        onSend()
      }}
    >
      {options.length > 0 && (
        <div className="mention-options" role="listbox" aria-label="Mention someone">
          {options.map((name) => (
            // mousedown, not click: keep the textarea focused so the keyboard stays up.
            <button
              key={name}
              type="button"
              role="option"
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => insertMention(name)}
            >
              @{name}
            </button>
          ))}
        </div>
      )}
      <textarea
        ref={textarea}
        value={draft}
        maxLength={charCap}
        rows={2}
        placeholder={budget > 0 ? 'Make your point… (@ to address someone)' : 'You have used all your messages.'}
        disabled={budget <= 0}
        enterKeyHint="send"
        onChange={(e) => {
          onDraft(e.target.value)
          onTyping(e.target.value.trim().length > 0)
          trackCaret(e)
        }}
        onBlur={() => onTyping(false)}
        onSelect={trackCaret}
        onKeyDown={(e) => {
          // Enter sends, Shift+Enter breaks the line. Leave Enter alone mid-IME composition.
          if (e.key !== 'Enter' && e.key !== 'Tab') return
          if (e.nativeEvent.isComposing) return
          // With suggestions open, Enter or Tab picks the first one instead.
          if (options.length > 0 && !e.shiftKey) {
            e.preventDefault()
            insertMention(options[0]!)
            return
          }
          if (e.key !== 'Enter' || e.shiftKey) return
          e.preventDefault()
          if (!locked && draft.trim()) onSend()
        }}
      />
      <div className="composer-row">
        <span className="muted">
          {remaining} characters · {budget} {budget === 1 ? 'message' : 'messages'} left
        </span>
        <button className="primary" type="submit" disabled={locked || !draft.trim()}>
          Send
        </button>
      </div>
    </form>
  )
}
