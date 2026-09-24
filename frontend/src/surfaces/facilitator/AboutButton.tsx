import { useEffect, useState } from 'react'
import { FrozenConfigPanel } from './FrozenConfigPanel'

/** The console's ⓘ: what Rethread is, what a facilitator sees, and what is frozen for today. */
export function AboutButton() {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  return (
    <>
      <button className="about-button" aria-label="About Rethread" title="About Rethread" onClick={() => setOpen(true)}>
        i
      </button>
      {open && (
        <div className="modal-backdrop" onClick={() => setOpen(false)}>
          <section className="modal about" role="dialog" aria-label="About Rethread" onClick={(e) => e.stopPropagation()}>
            <h2>About Rethread</h2>
            <p>
              A demonstrator for facilitated workshops. In moderated rooms a classifier reads each
              message before it is sent and may show its author a card; in unmoderated rooms it reads
              every message and stays silent. The author always decides. The point is the experience
              and the discussion afterwards, not measurement.
            </p>

            <h3>What you see as facilitator</h3>
            <ul>
              <li>Room sizes and message counts per room. Never content, flags, or which room is moderated.</li>
              <li>Never who is in which room. Someone who is stuck rejoins and is reseated.</li>
              <li>Cards appear only on their author's phone.</li>
              <li>The reveal pools by condition, never by room.</li>
            </ul>

            <h3>Worth saying out loud</h3>
            <ul>
              <li>The tool is wrong about one flag in four, at best.</li>
              <li>It sees one message at a time, with no thread, so it cannot judge misrepresentation.</li>
              <li>Its confidence is its own guess, not a probability.</li>
            </ul>

            <FrozenConfigPanel />

            <p className="muted">Version {__APP_VERSION__}</p>
            <button className="primary" onClick={() => setOpen(false)}>
              Close
            </button>
          </section>
        </div>
      )}
    </>
  )
}
