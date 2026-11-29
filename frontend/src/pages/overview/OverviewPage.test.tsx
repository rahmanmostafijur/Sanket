import { screen, within } from '@testing-library/react'
import { useLiveFeed } from '@/stores/liveFeed'
import { makeMatch, makeProfile } from '@/test/fixtures'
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
})
