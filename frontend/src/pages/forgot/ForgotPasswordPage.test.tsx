import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { setUnauthorizedHandler } from '@/api/client'
import ForgotPasswordPage from './ForgotPasswordPage'

const EMAIL = 'ada@example.com'
const NEUTRAL = 'If an account exists for this email, a link to reset the password is on its way.'

function renderPage() {
  const router = createMemoryRouter(
    [
      { path: '/forgot-password', element: <ForgotPasswordPage /> },
      { path: '/signin', element: <p>Sign-in page</p> },
    ],
    { initialEntries: ['/forgot-password'] },
  )
  render(<RouterProvider router={router} />)
  return router
}

function respond(status: number, body: unknown, headers: Record<string, string> = {}): void {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status, headers })))
}

async function request(email: string): Promise<void> {
  const user = userEvent.setup()
  if (email) await user.type(screen.getByLabelText('Email'), email)
  await user.click(screen.getByRole('button', { name: /send reset link/i }))
}

afterEach(() => {
  vi.unstubAllGlobals()
  setUnauthorizedHandler(null)
})

describe('ForgotPasswordPage', () => {
  it('posts the email and shows the neutral confirmation for a 202', async () => {
    respond(202, { message: 'ok' })
    renderPage()

    await request(`  ${EMAIL} `)

    expect(await screen.findByText(NEUTRAL)).toBeInTheDocument()
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/auth/forgot-password')
    expect(JSON.parse(init.body as string)).toEqual({ email: EMAIL })
    expect(screen.queryByRole('button', { name: /send reset link/i })).not.toBeInTheDocument()
  })

  it('shows exactly the same confirmation for a server error that is not a rate limit or a validation error', async () => {
    respond(500, { error: { code: 'internal_error', message: 'something broke for this account' } })
    renderPage()

    await request(EMAIL)

    expect(await screen.findByText(NEUTRAL)).toBeInTheDocument()
    expect(screen.queryByText(/something broke/)).not.toBeInTheDocument()
  })

  it('says how long to wait when rate limited', async () => {
    respond(429, { error: { code: 'rate_limited', message: 'too many requests' } }, { 'Retry-After': '30' })
    renderPage()

    await request(EMAIL)

    expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts. Try again in 30 seconds.')
    expect(screen.queryByText(NEUTRAL)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /send reset link/i })).toBeEnabled()
  })

  it('says so when the service cannot be reached, without the confirmation', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('offline'))))
    renderPage()

    await request(EMAIL)

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not reach Sanket.')
    expect(screen.queryByText(NEUTRAL)).not.toBeInTheDocument()
  })

  it('checks the email first and sends nothing when it is not usable', async () => {
    respond(202, { message: 'ok' })
    renderPage()

    await request('not-an-email')

    expect(await screen.findByText('Enter a valid email address, like name@example.com.')).toBeInTheDocument()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('adds a no-referrer policy while mounted and removes it afterwards', () => {
    const view = render(<RouterProvider router={createMemoryRouter([{ path: '/', element: <ForgotPasswordPage /> }])} />)

    expect(document.head.querySelector('meta[name="referrer"]')).toHaveAttribute('content', 'no-referrer')
    view.unmount()
    expect(document.head.querySelector('meta[name="referrer"]')).toBeNull()
  })

  it('keeps links from sending a referrer and leads back to sign-in', async () => {
    const router = renderPage()

    const link = screen.getByRole('link', { name: 'Sign in' })
    expect(link).toHaveAttribute('rel', 'noreferrer')
    await userEvent.setup().click(link)
    await waitFor(() => expect(router.state.location.pathname).toBe('/signin'))
  })
})
