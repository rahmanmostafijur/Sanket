import type { Match } from '@/api/types'

export type Coverage = Pick<Match, 'required_matched' | 'required_total' | 'required_missing'>

export interface CoverageView {
  /** "Matches 3 of 5 required skills", or "Matches all 5 required skills". */
  text: string
  /** The skills the job lacks; empty when it has them all. */
  missing: string[]
  full: boolean
}

function skills(count: number): string {
  return count === 1 ? '1 required skill' : `${count} required skills`
}

/** What to say about a job's required-skill coverage; null when the profile has no required skills. */
export function describeCoverage({ required_matched, required_total, required_missing }: Coverage): CoverageView | null {
  if (required_total <= 0) return null
  const matched = Math.min(Math.max(required_matched, 0), required_total)
  const full = matched === required_total
  return {
    full,
    text: full ? (required_total === 1 ? 'Matches the required skill' : `Matches all ${skills(required_total)}`) : `Matches ${matched} of ${skills(required_total)}`,
    missing: full ? [] : required_missing,
  }
}
