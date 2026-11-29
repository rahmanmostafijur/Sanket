import { screen, within } from '@testing-library/react'
import { useLiveFeed } from '@/stores/liveFeed'
import { JOB, makeMatch, makeProfile } from '@/test/fixtures'
import { renderWithApp, signIn, stubMatchesApi } from '@/test/matchesApi'
import DiscoverPage from './DiscoverPage'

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

const job = (id: number, title: string) => ({ ...JOB, job_id: id, title })

describe('the discover page for a signed-in user', () => {
  it('lists the latest jobs newest first, with a banner and no match sort, when there is no matching profile', async () => {
    stubMatchesApi([], [], [job(2, 'Newest role'), job(1, 'Older role')])
    renderWithApp(<DiscoverPage />)

    await screen.findByText('Newest role')
    const cards = screen.getAllByRole('article')
    expect(within(cards[0]!).getByText('Newest role')).toBeInTheDocument()
    expect(within(cards[1]!).getByText('Older role')).toBeInTheDocument()

    const banner = screen.getByRole('region', { name: 'Matching profile' })
    expect(within(banner).getByText('Create a matching profile to rank jobs for you')).toBeInTheDocument()
    expect(within(banner).getByRole('button', { name: 'Create matching profile' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Sort: Newest/ })).toBeInTheDocument()
    expect(screen.queryByText('No listed jobs')).not.toBeInTheDocument()
  })

  it('defaults to Best match, with no banner, once there is a matching profile', async () => {
    stubMatchesApi([makeProfile()], [makeMatch({ id: 1, job_id: 1, score: 0.9 })], [job(2, 'Newest role'), job(1, 'Older role')])
    renderWithApp(<DiscoverPage />)

    await screen.findByText('Newest role')
    expect(screen.getByRole('button', { name: /Sort: Best match/ })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Matching profile' })).not.toBeInTheDocument()
  })
})
