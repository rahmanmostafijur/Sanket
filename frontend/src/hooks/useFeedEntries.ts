import { useMemo } from 'react'
import type { Match } from '@/api/types'
import { compareMatches } from '@/features/match/rank'
import { useLiveFeed } from '@/stores/liveFeed'

export interface FeedEntry {
  match: Match
  /** When it arrived (live events) or was created (stored matches), ISO. */
  at: string
  /** Received over the live feed during this session. */
  isNew: boolean
}

/**
 * Stored matches and the live events received this session, in the shared ranking order
 * (features/match/rank.ts). A live match takes its place in that order and keeps its "new" marker.
 */
export function useFeedEntries(matches: readonly Match[], limit: number): FeedEntry[] {
  const received = useLiveFeed((s) => s.received)
  return useMemo(() => {
    const live = received
      .filter(({ event }) => event.status === 'active')
      .map(({ event, receivedAt }) => ({ match: event as Match, at: new Date(receivedAt).toISOString(), isNew: true }))
    const liveIds = new Set(live.map((entry) => entry.match.id))
    const stored = matches.filter((match) => !liveIds.has(match.id)).map((match) => ({ match, at: match.created_at, isNew: false }))
    return [...live, ...stored].sort((a, b) => compareMatches(a.match, b.match)).slice(0, limit)
  }, [received, matches, limit])
}
