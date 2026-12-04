import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { POLL_GIVE_UP_MS, STOPPED_NOTE } from '@/features/match/status'
import { useProfiles } from '@/hooks/data'
import { useSession } from '@/stores/session'
import { makeProfile } from '@/test/fixtures'
import { CheckAgain } from './CheckAgain'

/** Reads the profiles like every page does (which drives the automatic reading) and shows the action for the first one. */
function Probe() {
  const profiles = useProfiles().data
  const profile = profiles?.[0]
  return profile ? <CheckAgain profile={profile} withNote /> : null
}

function stubProfiles(status: 'preparing' | 'ready'): { reads: () => number } {
  let reads = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => {
      reads += 1
      return new Response(JSON.stringify({ items: [makeProfile({ matching_status: status })] }), { status: 200 })
    }),
  )
  return { reads: () => reads }
}

function renderProbe(): QueryClient {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Probe />
    </QueryClientProvider>,
  )
  return client
}

beforeEach(() => {
  useSession.setState({ activeProfileId: null, token: 'header.payload.signature' })
  vi.useFakeTimers({ shouldAdvanceTime: true })
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const stopped = async () => {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(POLL_GIVE_UP_MS + 60_000)
  })
}

describe('Check again', () => {
  it('is not shown while the page still reads the profiles by itself', async () => {
    stubProfiles('preparing')
    renderProbe()
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled())

    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000)
    })

    expect(screen.queryByRole('button', { name: 'Check again' })).not.toBeInTheDocument()
  })

  it('appears once the automatic reading has stopped, with a note saying so', async () => {
    stubProfiles('preparing')
    renderProbe()
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled())

    await stopped()

    expect(await screen.findByRole('button', { name: 'Check again' })).toBeInTheDocument()
    expect(screen.getByText(STOPPED_NOTE)).toBeInTheDocument()
  })

  it('reads the profiles right away and starts the automatic reading over', async () => {
    const api = stubProfiles('preparing')
    renderProbe()
    await waitFor(() => expect(api.reads()).toBe(1))
    await stopped()
    const frozen = api.reads()
    await act(async () => {
      await vi.advanceTimersByTimeAsync(120_000)
    })
    expect(api.reads()).toBe(frozen) // nothing reads any more

    await userEvent.click(await screen.findByRole('button', { name: 'Check again' }))

    await waitFor(() => expect(api.reads()).toBeGreaterThan(frozen)) // read now
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Check again' })).not.toBeInTheDocument())
    const resumed = api.reads()
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10_000)
    })
    expect(api.reads()).toBeGreaterThan(resumed) // and it keeps reading
  })

  it('is not shown for a profile that is not preparing', async () => {
    stubProfiles('ready')
    renderProbe()
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled())

    await stopped()

    expect(screen.queryByRole('button', { name: 'Check again' })).not.toBeInTheDocument()
  })
})
