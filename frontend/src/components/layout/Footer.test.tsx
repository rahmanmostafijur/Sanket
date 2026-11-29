import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router'
import NotFoundPage from '@/pages/NotFoundPage'
import ForgotPasswordPage from '@/pages/forgot/ForgotPasswordPage'
import AboutPage from '@/pages/public/AboutPage'
import ContactPage from '@/pages/public/ContactPage'
import PrivacyPage from '@/pages/public/PrivacyPage'
import TermsPage from '@/pages/public/TermsPage'
import ResetPasswordPage from '@/pages/reset/ResetPasswordPage'
import SignInPage from '@/pages/signin/SignInPage'
import SignUpPage from '@/pages/signup/SignUpPage'
import { useSession } from '@/stores/session'
import { AppShell } from './AppShell'
import { Footer } from './Footer'
import { PublicLayout } from './PublicLayout'

const LINKS: readonly (readonly [string, string])[] = [
  ['About', '/about'],
  ['Contact', '/contact'],
  ['Privacy Policy', '/privacy'],
  ['Terms', '/terms'],
]
const SIGNED_IN = `h.${btoa(JSON.stringify({ email: 'ada@example.com' }))}.s`

function renderRoutes(routes: RouteObject[], entry: string): void {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createMemoryRouter(routes, { initialEntries: [entry] })
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
}

function expectFooterLinks(): void {
  const footer = screen.getByRole('navigation', { name: 'Footer' })
  for (const [name, href] of LINKS) expect(within(footer).getByRole('link', { name })).toHaveAttribute('href', href)
}

beforeEach(() => {
  window.localStorage.clear()
  window.sessionStorage.clear()
  useSession.setState({ activeProfileId: null, token: null })
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 200 })))
})

afterEach(() => vi.unstubAllGlobals())

describe('footer', () => {
  it('shows the name and the four links, and nothing else', () => {
    renderRoutes([{ path: '/', element: <Footer /> }], '/')

    expectFooterLinks()
    expect(screen.getByRole('contentinfo')).toHaveTextContent(/^SanketAboutContactPrivacy PolicyTerms$/)
    expect(screen.getAllByRole('link')).toHaveLength(4)
  })

  it('is at the bottom of the content inside the app shell, next to the sidebar', () => {
    renderRoutes([{ path: '/', element: <AppShell />, children: [{ index: true, element: <p>Overview</p> }] }], '/')

    expectFooterLinks()
    expect(screen.getByRole('contentinfo').previousElementSibling).toBe(screen.getByRole('main'))
  })

  it('is on the 404 page inside the shell', () => {
    renderRoutes([{ path: '/', element: <AppShell />, children: [{ path: '*', element: <NotFoundPage /> }] }], '/nowhere')

    expect(screen.getByText('This page does not exist')).toBeInTheDocument()
    expectFooterLinks()
  })

  it.each([
    ['sign-in', '/signin', <SignInPage key="in" />],
    ['sign-up', '/signup', <SignUpPage key="up" />],
    ['forgot-password', '/forgot-password', <ForgotPasswordPage key="forgot" />],
    ['reset-password', '/reset-password', <ResetPasswordPage key="reset" />],
  ])('is on the %s page', (_name, path, element) => {
    renderRoutes([{ path, element }], path)

    expectFooterLinks()
  })

  it.each([
    ['about', '/about', <AboutPage key="about" />],
    ['contact', '/contact', <ContactPage key="contact" />],
    ['privacy', '/privacy', <PrivacyPage key="privacy" />],
    ['terms', '/terms', <TermsPage key="terms" />],
  ])('is on the %s page for a signed-out visitor, under a minimal header', (_name, path, element) => {
    renderRoutes([{ element: <PublicLayout />, children: [{ path, element }] }], path)

    expectFooterLinks()
    expect(screen.getByRole('link', { name: 'Sanket home' })).toHaveAttribute('href', '/')
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/signin')
  })

  it('puts a public page inside the app shell for a signed-in visitor', async () => {
    useSession.setState({ token: SIGNED_IN })
    renderRoutes([{ element: <PublicLayout />, children: [{ path: '/about', element: <AboutPage /> }] }], '/about')

    const heading = await screen.findByRole('heading', { name: 'About Sanket' })
    expect(screen.getByRole('main')).toContainElement(heading)
    expect(screen.getAllByRole('contentinfo')).toHaveLength(1)
    expectFooterLinks()
  })
})
