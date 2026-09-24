// @mentions are plain text in the message. These helpers only find and render them.

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

export type Segment = { text: string; mention?: string }

/** Split text into plain runs and `@Name` mentions of people actually in the room. */
export function splitMentions(text: string, members: string[]): Segment[] {
  if (members.length === 0) return [{ text }]
  // Longest names first, so "@Amber Heron" never matches as a shorter name.
  const names = [...members].sort((a, b) => b.length - a.length).map(escape)
  const pattern = new RegExp(`@(${names.join('|')})(?![\\w])`, 'gi')
  const segments: Segment[] = []
  let last = 0
  for (const match of text.matchAll(pattern)) {
    const at = match.index ?? 0
    if (at > last) segments.push({ text: text.slice(last, at) })
    const name = members.find((m) => m.toLowerCase() === match[1]!.toLowerCase()) ?? match[1]!
    segments.push({ text: match[0], mention: name })
    last = at + match[0].length
  }
  if (last < text.length) segments.push({ text: text.slice(last) })
  return segments
}

export function mentions(text: string, members: string[], name: string): boolean {
  return splitMentions(text, members).some((s) => s.mention === name)
}

/**
 * The mention being typed at the caret, if any: `@` at the start or after a space, then up
 * to two words (pseudonyms are "Adjective Noun").
 */
export function activeMention(draft: string, caret: number): { start: number; query: string } | null {
  const match = /(^|\s)@([^\s@]*(?: [^\s@]*)?)$/.exec(draft.slice(0, caret))
  if (!match) return null
  return { start: match.index + match[1]!.length, query: match[2]! }
}
