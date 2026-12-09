import { render, screen } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import type { ReactElement } from 'react'
import PrivacyPage from './PrivacyPage'
import TermsPage from './TermsPage'
import { DRAFT_NOTE } from './ReadingPage'

function renderPage(page: ReactElement): string {
  render(<RouterProvider router={createMemoryRouter([{ path: '/', element: page }])} />)
  return document.body.textContent ?? ''
}

describe('PrivacyPage', () => {
  it('shows the draft note at the top', () => {
    renderPage(<PrivacyPage />)

    expect(screen.getByRole('note')).toHaveTextContent(DRAFT_NOTE)
  })

  it('states what is stored, including the password hash and contact messages', () => {
    const text = renderPage(<PrivacyPage />)

    expect(text).toContain('password hash')
    expect(text).toContain('Your password itself is never stored')
    expect(text).toMatch(/career profile/i)
    expect(text).toMatch(/saved jobs|jobs you saved/i)
    expect(text).toContain('your name, email address, subject and message')
  })

  it('says the CV goes to a language-model provider and is not stored', () => {
    const text = renderPage(<PrivacyPage />)

    expect(text).toContain('Google Gemini')
    expect(text).toContain('not stored by Sanket')
    expect(text).toContain('Nothing from the draft is saved until you press Save')
  })

  it('says what lives in session storage and local storage, with no analytics or trackers', () => {
    const text = renderPage(<PrivacyPage />)

    expect(text).toContain('Session storage')
    expect(text).toContain('Your sign-in credential')
    expect(text).toContain('Local storage')
    expect(text).toContain('no analytics')
    expect(text).toContain('no advertising cookies')
    expect(text).toContain('no third-party trackers')
  })

  it('gives the retention it knows and the rights with how to use them', () => {
    const text = renderPage(<PrivacyPage />)

    expect(text).toContain('expire after a short time (30 minutes by default)')
    expect(text).not.toContain('expire after 30 minutes')
    expect(text).toMatch(/export my data/i)
    expect(text).toMatch(/delete my account/i)
    expect(text).toContain('Erasure')
    expect(text).toContain('Rectification')
  })

  it('links to the Contact and Terms pages', () => {
    renderPage(<PrivacyPage />)

    expect(screen.getAllByRole('link', { name: /contact/i })[0]).toHaveAttribute('href', '/contact')
    expect(screen.getByRole('link', { name: 'Terms' })).toHaveAttribute('href', '/terms')
  })
})

describe('TermsPage', () => {
  it('shows the draft note at the top', () => {
    renderPage(<TermsPage />)

    expect(screen.getByRole('note')).toHaveTextContent(DRAFT_NOTE)
  })

  it('says listings belong to their sources and that Sanket is not an employer or recruiter', () => {
    const text = renderPage(<TermsPage />)

    expect(text).toContain('belong to their sources')
    expect(text).toContain('not an employer or a recruiter')
  })
})
