import { render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import AboutPage from './AboutPage'
import { JOB_SOURCES } from './sources'

function renderAbout(): void {
  render(<RouterProvider router={createMemoryRouter([{ path: '/', element: <AboutPage /> }])} />)
}

describe('AboutPage', () => {
  it('explains the three steps and that every job links to its original listing', () => {
    renderAbout()

    const steps = screen.getAllByRole('heading', { level: 3 })
    expect(steps.map((step) => step.textContent)).toEqual(['Collect', 'Read', 'Match'])
    expect(screen.getByText(/Every job links to its original listing/)).toBeInTheDocument()
  })

  it('leaves the owner a placeholder for who built it', () => {
    renderAbout()

    expect(screen.getByText('[TODO owner: write a few sentences about who you are and why you built Sanket.]')).toBeInTheDocument()
  })

  it('credits every source with a link that opens in a new tab without an opener', () => {
    renderAbout()

    for (const source of JOB_SOURCES) {
      const link = screen.getAllByRole('link', { name: source.name }).find((item) => item.getAttribute('href') === source.url)
      expect(link).toBeDefined()
      expect(link).toHaveAttribute('target', '_blank')
      expect(link).toHaveAttribute('rel', 'noopener noreferrer')
      expect(screen.getByText(source.usage)).toBeInTheDocument()
    }
  })

  it('shows the Remotive credit line with a link and the note about its listings', () => {
    renderAbout()

    const credit = screen.getByText(/Remote jobs data provided by/)
    expect(credit).toHaveTextContent('Remote jobs data provided by Remotive. Each job links back to its original Remotive listing.')
    expect(within(credit).getByRole('link', { name: 'Remotive' })).toHaveAttribute('href', 'https://remotive.com')
  })
})
