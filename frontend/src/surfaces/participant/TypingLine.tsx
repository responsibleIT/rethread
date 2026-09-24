/** "Koala is writing…". Always takes its line, so the thread does not jump as it comes and goes. */
export function TypingLine({ typing, me }: { typing: string[]; me: string }) {
  const others = typing.filter((name) => name !== me)
  let text = ''
  if (others.length === 1) text = `${others[0]} is writing…`
  else if (others.length === 2) text = `${others[0]} and ${others[1]} are writing…`
  else if (others.length > 2) text = 'Several people are writing…'
  return (
    <div className="typing-line" aria-live="polite">
      {text}
    </div>
  )
}
