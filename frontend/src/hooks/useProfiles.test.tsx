import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import type { Profile } from '@/api/types'
import { POLL_GIVE_UP_MS, POLL_MAX_MS, POLL_START_MS, pollDelay } from '@/features/match/status'
import { restartProfilePolling } from '@/features/match/status'
import { useSession } from '@/stores/session'
import { makeProfile } from '@/test/fixtures'
import { useProfiles } from './data'

/** Answers each GET /profiles with the next list; the last one repeats. Returns how many times it was asked. */
function stubProfiles(...lists: Profile[][]): { reads: () => number; times: number[] } {
  let reads = 0
  const times: number[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => {
      const items = lists[Math.min(reads, lists.length - 1)]
      reads += 1
      times.push(Date.now())
      return new Response(JSON.stringify({ items }), { status: 200 })
    }),
  )
  return { reads: () => reads, times }
}

function setup() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const invalidate = vi.spyOn(client, 'invalidateQueries')
  const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>
  const view = renderHook(() => useProfiles(), { wrapper })
  return { ...view, invalidate, client }
}

const matchesInvalidated = (invalidate: ReturnType<typeof setup>['invalidate']) =>
  invalidate.mock.calls.some(([filters]) => Array.isArray(filters?.queryKey) && filters.queryKey[0] === 'matches')

beforeEach(() => {
  useSession.setState({ activeProfileId: null, token: 'header.payload.signature' })
  vi.useFakeTimers({ shouldAdvanceTime: true })
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('reading profiles while one is preparing', () => {
  it('reads again every few seconds until none is preparing, then stops', async () => {
    const api = stubProfiles([makeProfile({ matching_status: 'preparing' })], [makeProfile({ matching_status: 'preparing' })], [makeProfile({ matching_status: 'ready' })])
    const { result } = setup()

    await waitFor(() => expect(result.current.data?.[0]?.matching_status).toBe('preparing'))
    expect(api.reads()).toBe(1)

    await vi.advanceTimersByTimeAsync(POLL_START_MS)
    await waitFor(() => expect(api.reads()).toBe(2))

    await vi.advanceTimersByTimeAsync(pollDelay(1))
    await waitFor(() => expect(result.current.data?.[0]?.matching_status).toBe('ready'))
    expect(api.reads()).toBe(3)

    await vi.advanceTimersByTimeAsync(POLL_MAX_MS * 3)
    expect(api.reads()).toBe(3)
  })

  it('waits a little longer before each read, up to 30 seconds', async () => {
    const api = stubProfiles([makeProfile({ matching_status: 'preparing' })])
    setup()
    await waitFor(() => expect(api.reads()).toBe(1))

    const reads = 8
    while (api.reads() < reads) await vi.advanceTimersByTimeAsync(250)

    // The gap between one read and the next: 4, 6, 9, 13.5, 20.25, then 30 seconds.
    const gaps = api.times.slice(1, reads).map((time, i) => time - (api.times[i] ?? 0))
    gaps.forEach((gap, attempt) => {
      expect(gap).toBeGreaterThanOrEqual(pollDelay(attempt))
      expect(gap).toBeLessThan(pollDelay(attempt) + 600)
    })
    expect(gaps.at(-1)).toBeGreaterThanOrEqual(POLL_MAX_MS)
    expect(pollDelay(6)).toBe(POLL_MAX_MS)
  })

  it('stops reading after ten minutes, and a retry starts it again', async () => {
    const api = stubProfiles([makeProfile({ matching_status: 'preparing' })])
    const { client } = setup()
    await waitFor(() => expect(api.reads()).toBe(1))

    await vi.advanceTimersByTimeAsync(POLL_GIVE_UP_MS + POLL_MAX_MS)
    const stopped = api.reads()
    await vi.advanceTimersByTimeAsync(POLL_MAX_MS * 4)

    expect(api.reads()).toBe(stopped)
    expect(stopped).toBeLessThan(POLL_GIVE_UP_MS / POLL_START_MS) // far fewer than at a flat 4 seconds

    restartProfilePolling(client, stopped)
    await client.invalidateQueries({ queryKey: ['profiles'] })
    await vi.advanceTimersByTimeAsync(POLL_START_MS + 500)

    // The read the retry caused, and then one after the first, short wait.
    await waitFor(() => expect(api.reads()).toBe(stopped + 2))
  })

  it('does not poll when nothing is preparing', async () => {
    const api = stubProfiles([makeProfile({ matching_status: 'limited' })])
    const { result } = setup()

    await waitFor(() => expect(result.current.data).toHaveLength(1))
    await vi.advanceTimersByTimeAsync(POLL_START_MS * 3)

    expect(api.reads()).toBe(1)
  })

  it('reads the matches again once a preparing profile is done, and not before', async () => {
    stubProfiles([makeProfile({ matching_status: 'preparing' })], [makeProfile({ matching_status: 'ready' })])
    const { result, invalidate } = setup()

    await waitFor(() => expect(result.current.data?.[0]?.matching_status).toBe('preparing'))
    expect(matchesInvalidated(invalidate)).toBe(false)

    await vi.advanceTimersByTimeAsync(POLL_START_MS)
    await waitFor(() => expect(result.current.data?.[0]?.matching_status).toBe('ready'))

    expect(matchesInvalidated(invalidate)).toBe(true)
  })
})
