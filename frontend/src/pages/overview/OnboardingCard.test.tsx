import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { dismissOnboarding, markFreshSignUp, ONBOARDING_KEY, shouldShowOnboarding } from '@/lib/onboarding'
import { OnboardingCard } from './OnboardingCard'

function renderCard() {
  return render(
    <MemoryRouter>
      <OnboardingCard />
    </MemoryRouter>,
  )
}

beforeEach(() => window.localStorage.clear())

describe('OnboardingCard', () => {
  it('is not shown unless an account was just created', () => {
    renderCard()

    expect(screen.queryByRole('region', { name: 'Get started' })).not.toBeInTheDocument()
  })

  it('shows three steps with links after a fresh sign-up', () => {
    markFreshSignUp()
    renderCard()

    expect(screen.getByRole('link', { name: 'Import from your CV' })).toHaveAttribute('href', '/profile')
    expect(screen.getByRole('link', { name: 'Fill in your profile' })).toHaveAttribute('href', '/profile/personal')
    expect(screen.getByRole('link', { name: 'Browse jobs' })).toHaveAttribute('href', '/discover')
  })

  it('hides when dismissed and stays hidden after a reload', async () => {
    markFreshSignUp()
    const first = renderCard()

    await userEvent.setup().click(screen.getByRole('button', { name: 'Dismiss' }))

    expect(screen.queryByRole('region', { name: 'Get started' })).not.toBeInTheDocument()
    expect(window.localStorage.getItem(ONBOARDING_KEY)).toBe('dismissed')
    first.unmount()
    renderCard()
    expect(screen.queryByRole('region', { name: 'Get started' })).not.toBeInTheDocument()
  })

  it('comes back for the next fresh sign-up', () => {
    markFreshSignUp()
    dismissOnboarding()
    expect(shouldShowOnboarding()).toBe(false)

    markFreshSignUp()

    expect(shouldShowOnboarding()).toBe(true)
  })

  it('survives blocked storage without throwing', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })

    expect(() => markFreshSignUp()).not.toThrow()
    expect(shouldShowOnboarding()).toBe(false)
    expect(() => dismissOnboarding()).not.toThrow()
    vi.restoreAllMocks()
  })
})
