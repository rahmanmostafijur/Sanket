import { screen, within } from '@testing-library/react'
import { useLiveFeed } from '@/stores/liveFeed'
import { makeMatch, makeProfile } from '@/test/fixtures'
import { renderWithApp, signIn, stubMatchesApi } from '@/test/matchesApi'
import LiveMatchesPage from './LiveMatchesPage'

beforeEach(() => {
  signIn()
  useLiveFeed.setState({ received: [] })
})

afterEach(() => vi.unstubAllGlobals())

const titled = (id: number, title: string, rest: Parameters<typeof makeMatch>[0]) => {
  const base = makeMatch({ id, ...rest })
  return { ...base, job: base.job && { ...base.job, title } }
}

describe('the live matches page', () => {
  it('says the matches are being prepared instead of "waiting" while the profile is preparing', async () => {
    stubMatchesApi([makeProfile({ matching_status: 'preparing' })], [])
    renderWithApp(<LiveMatchesPage />)

    expect(await screen.findByText('Preparing your matches')).toBeInTheDocument()
    expect(screen.getByText('Scoring the jobs we already have. This takes a moment.')).toBeInTheDocument()
    expect(screen.queryByText('Waiting for matches')).not.toBeInTheDocument()
  })

  it('says matching is delayed, with a Retry, instead of "waiting" while the profile is delayed', async () => {
    stubMatchesApi([makeProfile({ matching_status: 'delayed' })], [])
    renderWithApp(<LiveMatchesPage />)

    expect(await screen.findByText('Matching is delayed')).toBeInTheDocument()
    expect(screen.getByText('Matching is taking longer than usual. Your profile will be matched when it is ready.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
    expect(screen.queryByText('Waiting for matches')).not.toBeInTheDocument()
  })

  it('waits for matches when a ready profile has none', async () => {
    stubMatchesApi([makeProfile()], [])
    renderWithApp(<LiveMatchesPage />)

    expect(await screen.findByText('Waiting for matches')).toBeInTheDocument()
    expect(screen.queryByText('Preparing your matches')).not.toBeInTheDocument()
  })

  it('lists matches by required-skill coverage before score, each with its coverage label', async () => {
    stubMatchesApi(
      [makeProfile()],
      [
        titled(1, 'Partial but high score', { score: 0.95, required_matched: 1, required_total: 2, required_missing: ['Go'] }),
        titled(2, 'Covers everything', { score: 0.6, required_matched: 2, required_total: 2 }),
      ],
    )
    renderWithApp(<LiveMatchesPage />)

    await screen.findByText('Covers everything')
    const rows = screen.getAllByRole('listitem')
    expect(within(rows[0]!).getByText('Covers everything')).toBeInTheDocument()
    expect(within(rows[0]!).getByText('Matches all 2 required skills')).toBeInTheDocument()
    expect(within(rows[1]!).getByText('Matches 1 of 2 required skills')).toBeInTheDocument()
    expect(within(rows[1]!).getByText('Missing: Go')).toBeInTheDocument()
  })
})
