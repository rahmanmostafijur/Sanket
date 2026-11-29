import { render, screen } from '@testing-library/react'
import { makeMatch } from '@/test/fixtures'
import { CoverageLabel } from './CoverageLabel'

describe('CoverageLabel', () => {
  it('renders nothing when the profile has no required skills', () => {
    const { container } = render(<CoverageLabel match={makeMatch({ required_total: 0 })} />)

    expect(container).toBeEmptyDOMElement()
  })

  it('shows the count and the missing skills for a partial match, in the amber tone', () => {
    render(<CoverageLabel match={makeMatch({ required_matched: 3, required_total: 5, required_missing: ['Kubernetes', 'Go'] })} />)

    const label = screen.getByText('Matches 3 of 5 required skills')
    expect(label.className).toContain('text-amber')
    expect(screen.getByText('Missing: Kubernetes, Go')).toBeInTheDocument()
  })

  it('shows a positive label and no missing line when every required skill is there', () => {
    render(<CoverageLabel match={makeMatch({ required_matched: 5, required_total: 5 })} />)

    expect(screen.getByText('Matches all 5 required skills').className).toContain('text-accent')
    expect(screen.queryByText(/Missing/)).not.toBeInTheDocument()
  })

  it('accepts anything shaped like a coverage, such as a live event', () => {
    render(<CoverageLabel match={{ required_matched: 1, required_total: 2, required_missing: ['Rust'] }} />)

    expect(screen.getByText('Matches 1 of 2 required skills')).toBeInTheDocument()
    expect(screen.getByText('Missing: Rust')).toBeInTheDocument()
  })
})
