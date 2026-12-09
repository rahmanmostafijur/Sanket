import { render, screen } from '@testing-library/react'
import type { MatchComponents } from '@/api/types'
import { makeMatch } from '@/test/fixtures'
import { MatchBreakdown } from './MatchBreakdown'

const components: MatchComponents = {
  cosine: { value: 0.8, part: 0.7, weight: 0.5, min: 0.5, ok: true },
  skills: { part: 0.5, weight: 0.35, required_hits: ['Python'], required_missing: ['Go'], preferred_hits: [] },
  coverage: { required_matched: 1, required_total: 2, strict: false },
}

describe('MatchBreakdown', () => {
  it('shows how many required skills the job has and which it lacks', () => {
    render(<MatchBreakdown match={makeMatch({ components, required_matched: 1, required_total: 2, required_missing: ['Go'] })} />)

    expect(screen.getByText('Matches 1 of 2 required skills')).toBeInTheDocument()
    expect(screen.getByText('Missing: Go')).toBeInTheDocument()
  })

  it('shows no coverage label for a profile without required skills', () => {
    render(<MatchBreakdown match={makeMatch({ components })} />)

    expect(screen.queryByTestId('coverage-label')).not.toBeInTheDocument()
  })

  it('shows the semantic part when there is one and no note about it', () => {
    render(<MatchBreakdown match={makeMatch({ components })} />)

    expect(screen.getByText(/Fit by meaning/)).toBeInTheDocument()
    expect(screen.queryByText(/Not scored on meaning/)).not.toBeInTheDocument()
  })

  it('drops the semantic part and says so when there is no embedding to compare', () => {
    const noEmbedding = { ...components, cosine: { value: null, part: null, weight: 0.5, min: 0.5, ok: true } }
    render(<MatchBreakdown match={makeMatch({ components: noEmbedding })} />)

    expect(screen.queryByText(/Fit by meaning/)).not.toBeInTheDocument()
    expect(screen.getByText('Not scored on meaning for this match: it was scored on skills and words.')).toBeInTheDocument()
  })
})
