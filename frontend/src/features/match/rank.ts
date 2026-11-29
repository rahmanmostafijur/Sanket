import type { Match } from '@/api/types'

/**
 * The one order matches are listed in: required-skill coverage first (more required skills
 * matched ranks higher, whatever the score), then score descending, then newest first. A job with
 * none of the required skills is never returned for a profile that has required skills, so there
 * is nothing to rank below zero coverage here. The id breaks the last tie so the order is stable.
 */
export function compareMatches(a: Match, b: Match): number {
  return (
    b.required_matched - a.required_matched ||
    b.score - a.score ||
    Date.parse(b.created_at) - Date.parse(a.created_at) ||
    b.id - a.id
  )
}

/** A ranked copy; the input is left alone. */
export function rankMatches(matches: readonly Match[]): Match[] {
  return [...matches].sort(compareMatches)
}

/** Like `compareMatches` for jobs that may have no match: those go last. */
export function compareOptionalMatches(a: Match | undefined, b: Match | undefined): number {
  if (a && b) return compareMatches(a, b)
  if (a) return -1
  if (b) return 1
  return 0
}
