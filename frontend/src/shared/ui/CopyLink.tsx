import { useState } from 'react'

/**
 * Copies a link and says so. navigator.clipboard exists only in secure contexts (HTTPS or
 * localhost), and the console is often opened over plain http on a hotspot, so there is an
 * older fallback that works everywhere.
 */
async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // Fall through to the fallback.
  }
  const area = document.createElement('textarea')
  area.value = text
  area.setAttribute('readonly', '')
  area.style.position = 'fixed'
  area.style.opacity = '0'
  document.body.appendChild(area)
  area.select()
  let ok = false
  try {
    ok = document.execCommand('copy')
  } catch {
    ok = false
  }
  document.body.removeChild(area)
  return ok
}

export function CopyLink({ url }: { url: string }) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  const copy = async () => {
    setState((await copyText(url)) ? 'copied' : 'failed')
    setTimeout(() => setState('idle'), 2000)
  }
  return (
    <div className="copy-link">
      {/* Selectable too, in case copying is blocked: the link can always be copied by hand. */}
      <input readOnly value={url} onFocus={(e) => e.currentTarget.select()} aria-label="Join link" />
      <button type="button" onClick={copy}>
        {state === 'copied' ? 'Copied ✓' : state === 'failed' ? 'Select and copy' : 'Copy link'}
      </button>
    </div>
  )
}
