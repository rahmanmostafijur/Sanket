import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import type { Profile } from '@/api/types'
import { PREPARING_POLL_MS } from '@/features/match/status'
import { useSession } from '@/stores/session'
import { makeProfile } from '@/test/fixtures'
import { useProfiles } from './data'

/** Answers each GET /profiles with the next list; the last one repeats. Returns how many times it was asked. */
function stubProfiles(...lists: Profile[][]): { reads: () => number } {
  let reads = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => {
      const items = lists[Math.min(reads, lists.length - 1)]
      reads += 1
      return new Response(JSON.stringify({ items }), { status: 200 })
    }),
  )
  return { reads: () => reads }
}

function setup() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const invalidate = vi.spyOn(client, 'invalidateQueries')
  const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>
  const view = renderHook(() => useProfiles(), { wrapper })
  return { ...view, invalidate }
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

    await vi.advanceTimersByTimeAsync(PREPARING_POLL_MS)
    await waitFor(() => expect(api.reads()).toBe(2))

    await vi.advanceTimersByTimeAsync(PREPARING_POLL_MS)
    await waitFor(() => expect(result.current.data?.[0]?.matching_status).toBe('ready'))
    expect(api.reads()).toBe(3)

    await vi.advanceTimersByTimeAsync(PREPARING_POLL_MS * 3)
    expect(api.reads()).toBe(3)
  })

  it('does not poll when nothing is preparing', async () => {
    const api = stubProfiles([makeProfile({ matching_status: 'limited' })])
    const { result } = setup()

    await waitFor(() => expect(result.current.data).toHaveLength(1))
    await vi.advanceTimersByTimeAsync(PREPARING_POLL_MS * 3)

    expect(api.reads()).toBe(1)
  })

  it('reads the matches again once a preparing profile is done, and not before', async () => {
    stubProfiles([makeProfile({ matching_status: 'preparing' })], [makeProfile({ matching_status: 'ready' })])
    const { result, invalidate } = setup()

    await waitFor(() => expect(result.current.data?.[0]?.matching_status).toBe('preparing'))
    expect(matchesInvalidated(invalidate)).toBe(false)

    await vi.advanceTimersByTimeAsync(PREPARING_POLL_MS)
    await waitFor(() => expect(result.current.data?.[0]?.matching_status).toBe('ready'))

    expect(matchesInvalidated(invalidate)).toBe(true)
  })
})
