import { Fragment } from 'react'
import { Link } from 'react-router'

const JOB_LINK = /\[([^\]]+)\]\((\/jobs\/\d+)\)/g

/** Text with its job links made into links. Anything else stays plain text: nothing is read as markup. */
function Inline({ text }: { text: string }) {
  const parts: (string | { label: string; to: string })[] = []
  let last = 0
  for (const match of text.matchAll(JOB_LINK)) {
    if (match.index > last) parts.push(text.slice(last, match.index))
    parts.push({ label: match[1] ?? '', to: match[2] ?? '' })
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push(text.slice(last))
  return (
    <>
      {parts.map((part, index) =>
        typeof part === 'string' ? (
          <Fragment key={index}>{part}</Fragment>
        ) : (
          <Link key={index} to={part.to} className="font-medium text-accent underline underline-offset-2 hover:text-accent-strong">
            {part.label}
          </Link>
        ),
      )}
    </>
  )
}

const BULLET = /^\s*[-*]\s+/

/** An answer as paragraphs and bullet lists. */
export function AnswerText({ text }: { text: string }) {
  const blocks: { bullets: boolean; lines: string[] }[] = []
  for (const line of text.split('\n')) {
    if (!line.trim()) continue
    const bullet = BULLET.test(line)
    const previous = blocks[blocks.length - 1]
    const content = bullet ? line.replace(BULLET, '') : line.trim()
    if (previous && previous.bullets === bullet && bullet) previous.lines.push(content)
    else blocks.push({ bullets: bullet, lines: [content] })
  }
  return (
    <div className="space-y-2.5 text-body leading-relaxed text-fg-2">
      {blocks.map((block, index) =>
        block.bullets ? (
          <ul key={index} className="list-disc space-y-1.5 pl-5">
            {block.lines.map((line, i) => <li key={i}><Inline text={line} /></li>)}
          </ul>
        ) : (
          <p key={index}><Inline text={block.lines.join(' ')} /></p>
        ),
      )}
    </div>
  )
}
