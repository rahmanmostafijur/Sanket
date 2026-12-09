/**
 * Turns a job description (plain text from the API, bullets as "- " lines) into renderable blocks.
 * It produces data only; React escapes every string, so nothing here can inject markup.
 */
export type DescriptionBlock =
  | { kind: 'p' | 'h'; text: string }
  | { kind: 'ul' | 'ol'; items: string[] }

const BULLET = /^[-•*–]\s+(.*)$/
const LONE_MARKER = /^[-•*–]$/
const NUMBERED = /^\d{1,2}[.)]\s+(.*)$/
const MAX_HEADING_LENGTH = 60

function withItem(blocks: DescriptionBlock[], kind: 'ul' | 'ol', item: string): DescriptionBlock[] {
  const last = blocks[blocks.length - 1]
  if (last?.kind === kind) return [...blocks.slice(0, -1), { kind, items: [...last.items, item] }]
  return [...blocks, { kind, items: [item] }]
}

const MAX_PLAIN_HEADING_LENGTH = 40
const MAX_PLAIN_HEADING_WORDS = 6
const SENTENCE_END = /[.!?:;)"”']$/
const ENDS_LIKE_A_HEADING = /[.,;!?)\]]$/

/** "Heading:" lines are always headings. */
function isColonHeading(line: string): boolean {
  return line.length <= MAX_HEADING_LENGTH && line.endsWith(':') && line.length > 1
}

/**
 * A short capitalised line with no closing punctuation, such as "Role Overview" or "How we hire",
 * that starts a section: it follows a blank line, a finished sentence or a list, and content follows it.
 * A line that merely wraps the end of a sentence does not qualify.
 */
function isPlainHeading(line: string, previous: string | null, afterBlank: boolean, hasNext: boolean): boolean {
  if (!hasNext || line.length > MAX_PLAIN_HEADING_LENGTH) return false
  if (line.split(/\s+/).length > MAX_PLAIN_HEADING_WORDS) return false
  if (!/^[\p{Lu}\d]/u.test(line) || ENDS_LIKE_A_HEADING.test(line)) return false
  if (BULLET.test(line) || NUMBERED.test(line)) return false
  const startsSection = previous === null || afterBlank || SENTENCE_END.test(previous) || BULLET.test(previous) || NUMBERED.test(previous)
  return startsSection
}

/**
 * Paragraphs, "Heading:" lines, bullet lists and numbered lists. A bullet marker that sits alone on
 * its line (list items that wrapped their text in a paragraph) takes the next non-empty line.
 */
export function descriptionBlocks(text: string): DescriptionBlock[] {
  let blocks: DescriptionBlock[] = []
  let markerPending = false
  let paragraphBreak = true
  let previous: string | null = null
  const lines = text.split('\n').map((raw) => raw.trim())
  const lastContent = lines.reduce((last, line, index) => (line ? index : last), -1)
  for (const [index, line] of lines.entries()) {
    if (!line) {
      paragraphBreak = true
      continue
    }
    const before = previous
    const afterBlank = paragraphBreak
    previous = line
    if (LONE_MARKER.test(line)) {
      markerPending = true
      continue
    }
    const bullet = BULLET.exec(line)
    const numbered = NUMBERED.exec(line)
    if (markerPending || bullet) {
      blocks = withItem(blocks, 'ul', markerPending ? line : (bullet?.[1] ?? line).trim())
      markerPending = false
    } else if (numbered) {
      blocks = withItem(blocks, 'ol', (numbered[1] ?? line).trim())
    } else if (isColonHeading(line)) {
      blocks = [...blocks, { kind: 'h', text: line.slice(0, -1).trim() }]
    } else if (isPlainHeading(line, before, afterBlank, index < lastContent)) {
      blocks = [...blocks, { kind: 'h', text: line }]
    } else {
      const last = blocks[blocks.length - 1]
      blocks =
        last?.kind === 'p' && !paragraphBreak
          ? [...blocks.slice(0, -1), { kind: 'p', text: `${last.text}\n${line}` }]
          : [...blocks, { kind: 'p', text: line }]
    }
    paragraphBreak = false
  }
  return blocks
}
