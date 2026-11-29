import { renderHook } from '@testing-library/react'
import type { MatchEvent } from '@/api/types'
import { useLiveFeed } from '@/stores/liveFeed'
import { makeMatch } from '@/test/fixtures'
import { useFeedEntries } from './useFeedEntries'

function liveEvent(overrides: Partial<MatchEvent>): MatchEvent {
  return { ...makeMatch(overrides), reactivated: false, ...overrides }
}

beforeEach(() => useLiveFeed.setState({ received: [] }))

describe('useFeedEntries', () => {
  it('ranks by required-skill coverage, then score, with no match forced to the top for being live', () => {
    const stored = [
      makeMatch({ id: 1, score: 0.9, required_matched: 1, required_total: 2 }),
      makeMatch({ id: 2, score: 0.6, required_matched: 2, required_total: 2 }),
    ]
    useLiveFeed.setState({ received: [{ event: liveEvent({ id: 3, score: 0.99, required_matched: 0, required_total: 2 }), receivedAt: Date.now() }] })

    const { result } = renderHook(() => useFeedEntries(stored, 10))

    expect(result.current.map((entry) => entry.match.id)).toEqual([2, 1, 3])
  })

  it('keeps the new marker on a live match that ranks first, and only on live matches', () => {
    const stored = [makeMatch({ id: 1, score: 0.5, required_matched: 1, required_total: 2 })]
    useLiveFeed.setState({ received: [{ event: liveEvent({ id: 2, score: 0.4, required_matched: 2, required_total: 2 }), receivedAt: Date.now() }] })

    const { result } = renderHook(() => useFeedEntries(stored, 10))

    expect(result.current.map((entry) => [entry.match.id, entry.isNew])).toEqual([[2, true], [1, false]])
  })

  it('lists a match once when it is both stored and live, as new', () => {
    const stored = [makeMatch({ id: 1, score: 0.5 })]
    useLiveFeed.setState({ received: [{ event: liveEvent({ id: 1, score: 0.8 }), receivedAt: Date.now() }] })

    const { result } = renderHook(() => useFeedEntries(stored, 10))

    expect(result.current).toHaveLength(1)
    expect(result.current[0]).toMatchObject({ isNew: true, match: { score: 0.8 } })
  })

  it('leaves out a withdrawn live match and applies the limit after ranking', () => {
    const stored = [makeMatch({ id: 1, score: 0.3 }), makeMatch({ id: 2, score: 0.9 })]
    useLiveFeed.setState({ received: [{ event: liveEvent({ id: 3, score: 1, status: 'withdrawn' }), receivedAt: Date.now() }] })

    const { result } = renderHook(() => useFeedEntries(stored, 1))

    expect(result.current.map((entry) => entry.match.id)).toEqual([2])
  })
})
