import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { markFreshSignUp } from '@/lib/onboarding'
import { useLiveFeed } from '@/stores/liveFeed'
import { JOB, makeMatch, makeProfile } from '@/test/fixtures'
import { renderWithApp, signIn, stubMatchesApi } from '@/test/matchesApi'
import OverviewPage from './OverviewPage'

// jsdom has no ResizeObserver, which Radix measures with.
globalThis.ResizeObserver ??= class {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}

beforeEach(() => {
  signIn()
  useLiveFeed.setState({ received: [] })
})

afterEach(() => vi.unstubAllGlobals())

const titled = (id: number, title: string, rest: Parameters<typeof makeMatch>[0]) => {
  const base = makeMatch({ id, ...rest })
  return { ...base, job: base.job && { ...base.job, title } }
}

describe('the overview page', () => {
  it('says "Preparing your matches" instead of "No matches yet" while the profile is preparing', async () => {
    stubMatchesApi([makeProfile({ matching_status: 'preparing' })], [])
    renderWithApp(<OverviewPage />)

    expect((await screen.findAllByText('Preparing your matches')).length).toBeGreaterThan(0)
    expect(screen.queryByText('No matches yet')).not.toBeInTheDocument()
  })

  it('says matching is delayed, with a Retry, while the profile is delayed', async () => {
    stubMatchesApi([makeProfile({ matching_status: 'delayed' })], [])
    renderWithApp(<OverviewPage />)

    expect(await screen.findByText('Matching is delayed')).toBeInTheDocument()
    expect(screen.getByText('Matching is taking longer than usual. Your profile will be matched when it is ready.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
    expect(screen.queryByText('No matches yet')).not.toBeInTheDocument()
  })

  it('says "No matches yet" for a ready profile with none', async () => {
    stubMatchesApi([makeProfile()], [])
    renderWithApp(<OverviewPage />)

    expect(await screen.findByText('No matches yet')).toBeInTheDocument()
    expect(screen.queryByText('Preparing your matches')).not.toBeInTheDocument()
  })

  it('orders cards by required-skill coverage before score and labels each one', async () => {
    stubMatchesApi(
      [makeProfile()],
      [
        titled(1, 'Partial but high score', { score: 0.95, required_matched: 1, required_total: 3, required_missing: ['Kubernetes', 'Go'] }),
        titled(2, 'Covers everything', { score: 0.6, required_matched: 3, required_total: 3 }),
      ],
    )
    renderWithApp(<OverviewPage />)

    const region = await screen.findByRole('region', { name: 'Matching jobs' })
    await within(region).findByText('Covers everything')
    const cards = within(region).getAllByRole('article')
    expect(within(cards[0]!).getByText('Covers everything')).toBeInTheDocument()
    expect(within(cards[0]!).getByText('Matches all 3 required skills')).toBeInTheDocument()
    expect(within(cards[1]!).getByText('Partial but high score')).toBeInTheDocument()
    expect(within(cards[1]!).getByText('Matches 1 of 3 required skills')).toBeInTheDocument()
    expect(within(cards[1]!).getByText('Missing: Kubernetes, Go')).toBeInTheDocument()
  })

  it('defaults to Best match, with no banner, once there is a matching profile', async () => {
    stubMatchesApi([makeProfile()], [titled(1, 'A matched job', { score: 0.8 })])
    renderWithApp(<OverviewPage />)

    await within(await screen.findByRole('region', { name: 'Matching jobs' })).findByText('A matched job')
    expect(screen.getByRole('button', { name: /Sort: Best match/ })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Matching profile' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Latest jobs' })).not.toBeInTheDocument()
  })

  it('shows the latest jobs newest first, like a guest, with a banner when there is no matching profile', async () => {
    const job = (id: number, title: string) => ({ ...JOB, job_id: id, title })
    stubMatchesApi([], [], [job(2, 'Newest role'), job(1, 'Older role')])
    renderWithApp(<OverviewPage />)

    const latest = await screen.findByRole('region', { name: 'Latest jobs' })
    await within(latest).findByText('Newest role')
    const cards = within(latest).getAllByRole('article')
    expect(within(cards[0]!).getByText('Newest role')).toBeInTheDocument()
    expect(within(cards[1]!).getByText('Older role')).toBeInTheDocument()

    const banner = screen.getByRole('region', { name: 'Matching profile' })
    expect(within(banner).getByText('Create a matching profile to rank jobs for you')).toBeInTheDocument()
    expect(within(banner).getByRole('button', { name: 'Create matching profile' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Sort: Newest/ })).toBeInTheDocument()
    expect(screen.queryByText('Create your matching profile')).not.toBeInTheDocument()
    expect(screen.queryByText(/All Jobs/)).not.toBeInTheDocument()
    const jobCalls = vi.mocked(fetch).mock.calls.map(([url]) => String(url)).filter((url) => url.startsWith('/api/jobs'))
    expect(jobCalls.length).toBeGreaterThan(0)
    expect(jobCalls.every((url) => url.includes('sort=newest'))).toBe(true)
  })

  it('hides the matching-profile banner while the getting-started card is showing', async () => {
    markFreshSignUp()
    stubMatchesApi([], [], [{ ...JOB, job_id: 1, title: 'Newest role' }])
    renderWithApp(<OverviewPage />)

    expect(await screen.findByRole('region', { name: 'Get started' })).toBeInTheDocument()
    await within(await screen.findByRole('region', { name: 'Latest jobs' })).findByText('Newest role')
    expect(screen.queryByRole('region', { name: 'Matching profile' })).not.toBeInTheDocument()
  })

  it('shows the matching-profile banner once the getting-started card is dismissed', async () => {
    markFreshSignUp()
    stubMatchesApi([], [], [{ ...JOB, job_id: 1, title: 'Newest role' }])
    renderWithApp(<OverviewPage />)
    await within(await screen.findByRole('region', { name: 'Latest jobs' })).findByText('Newest role')

    await userEvent.setup().click(screen.getByRole('button', { name: 'Dismiss' }))

    expect(screen.queryByRole('region', { name: 'Get started' })).not.toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Matching profile' })).getByText('Create a matching profile to rank jobs for you')).toBeInTheDocument()
  })
})
