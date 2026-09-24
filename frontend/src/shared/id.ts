/**
 * A random id for a client-side message. Not `crypto.randomUUID()`: that exists only in
 * secure contexts (HTTPS or localhost), and phones reach a laptop over plain http on the LAN.
 * `getRandomValues` is available everywhere.
 */
export function randomId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
}
