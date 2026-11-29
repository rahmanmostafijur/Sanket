import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { setUnauthorizedHandler } from '@/api/client'
import ResetPasswordPage from './ResetPasswordPage'
import { tokenFromHash } from './resetToken'

const TOKEN = 'abc123_-token'
const PASSWORD = 'a long enough passphrase'

function renderAt(url: string) {
  // The address bar is what the page scrubs, so it has to hold the same URL as the router.
  window.history.replaceState(null, '', url)
  const router = createMemoryRouter(
    [
      { path: '/reset-password', element: <ResetPasswordPage /> },
      { path: '/signin', element: <p>Sign-in page</p> },
      { path: '/forgot-password', element: <p>Forgot page</p> },
    ],
    { initialEntries: [url] },
  )
  render(<RouterProvider router={router} />)
  return router
}

function respond(status: number, body: unknown): void {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })))
}

async function submitNewPassword(password = PASSWORD, confirm = PASSWORD): Promise<void> {
  const user = userEvent.setup()
  if (password) await user.type(screen.getByLabelText('New password'), password)
  if (confirm) await user.type(screen.getByLabelText('Confirm new password'), confirm)
  await user.click(screen.getByRole('button', { name: /set new password/i }))
}

afterEach(() => {
  vi.unstubAllGlobals()
  setUnauthorizedHandler(null)
  window.history.replaceState(null, '', '/')
})

describe('tokenFromHash', () => {
  it.each([
    ['#token=abc', 'abc'],
    ['token=abc', 'abc'],
    ['#token=abc&other=1', 'abc'],
    ['#token=%20abc%20', 'abc'],
  ])('reads %s', (hash, expected) => {
    expect(tokenFromHash(hash)).toBe(expected)
  })

  it.each([[''], ['#'], ['#token='], ['#other=abc'], [`#token=${'a'.repeat(2000)}`]])('finds no token in %s', (hash) => {
    expect(tokenFromHash(hash)).toBeNull()
  })
})

describe('ResetPasswordPage', () => {
  it('reads the token from the fragment and removes it from the address bar', async () => {
    renderAt(`/reset-password?x=1#token=${TOKEN}`)

    await waitFor(() => expect(window.location.hash).toBe(''))
    expect(window.location.pathname).toBe('/reset-password')
    expect(window.location.search).toBe('')
    expect(window.location.href).not.toContain(TOKEN)
    expect(screen.getByLabelText('New password')).toBeInTheDocument()
  })

  it('sends the token it kept, shows success and offers to sign in', async () => {
    respond(200, { message: 'password updated' })
    const router = renderAt(`/reset-password#token=${TOKEN}`)

    await submitNewPassword()

    expect(await screen.findByText(/Your password has been changed/)).toBeInTheDocument()
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/auth/reset-password')
    expect(JSON.parse(init.body as string)).toEqual({ token: TOKEN, password: PASSWORD })
    await userEvent.setup().click(screen.getByRole('button', { name: 'Sign in' }))
    expect(router.state.location.pathname).toBe('/signin')
  })

  it('shows only the success message and the Sign in button after a reset', async () => {
    respond(200, { message: 'password updated' })
    renderAt(`/reset-password#token=${TOKEN}`)

    await submitNewPassword()

    expect(await screen.findByText('Password changed')).toBeInTheDocument()
    expect(screen.queryByText('Choose a new password')).not.toBeInTheDocument()
    expect(screen.queryByText(/Pick a password you have not used before/)).not.toBeInTheDocument()
    expect(screen.queryByText('Back to sign in')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('New password')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /set new password/i })).not.toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Your password has been changed.')
    expect(screen.getAllByRole('button', { name: 'Sign in' })).toHaveLength(1)
  })

  it('keeps the heading, description and back link while the form is showing', () => {
    renderAt(`/reset-password#token=${TOKEN}`)

    expect(screen.getByText('Choose a new password')).toBeInTheDocument()
    expect(screen.getByText(/Pick a password you have not used before/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to sign in' })).toBeInTheDocument()
  })

  it('says the link is invalid or expired on a 400 and links to a new request', async () => {
    respond(400, { error: { code: 'bad_request', message: 'this link is invalid or has expired' } })
    const router = renderAt(`/reset-password#token=${TOKEN}`)

    await submitNewPassword()

    expect(await screen.findByRole('alert')).toHaveTextContent('This link is invalid or has expired.')
    expect(screen.queryByLabelText('New password')).not.toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('link', { name: 'Request a new link' }))
    expect(router.state.location.pathname).toBe('/forgot-password')
  })

  it('shows the same invalid-link message when there is no token and sends nothing', () => {
    respond(200, { message: 'unused' })
    renderAt('/reset-password')

    expect(screen.getByRole('alert')).toHaveTextContent('This link is invalid or has expired.')
    expect(screen.getByRole('link', { name: 'Request a new link' })).toBeInTheDocument()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('shows the common-password message next to the new password', async () => {
    respond(422, {
      error: {
        code: 'validation_error',
        message: 'the request is invalid',
        details: [{ loc: ['body', 'password'], msg: 'choose a less common password', type: 'value_error' }],
      },
    })
    renderAt(`/reset-password#token=${TOKEN}`)

    await submitNewPassword()

    expect(await screen.findByText('Choose a less common password.')).toBeInTheDocument()
    expect(screen.getByLabelText('New password')).toHaveAttribute('aria-invalid', 'true')
  })

  it('shows live length and match feedback and checks the fields before sending', async () => {
    respond(200, { message: 'unused' })
    const user = userEvent.setup()
    renderAt(`/reset-password#token=${TOKEN}`)

    await user.type(screen.getByLabelText('New password'), 'short')
    expect(screen.getByText('5 / 12 characters')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Confirm new password'), 'shor')
    expect(document.querySelector('[aria-live="polite"]')).toHaveTextContent('Passwords do not match')
    await user.click(screen.getByRole('button', { name: /set new password/i }))

    expect(await screen.findByText('Use at least 12 characters.')).toBeInTheDocument()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('has show/hide buttons on both fields and the right autocomplete values', async () => {
    renderAt(`/reset-password#token=${TOKEN}`)

    expect(screen.getAllByRole('button', { name: 'Show password' })).toHaveLength(2)
    expect(screen.getByLabelText('New password')).toHaveAttribute('autocomplete', 'new-password')
    expect(screen.getByLabelText('Confirm new password')).toHaveAttribute('autocomplete', 'new-password')
  })

  it('adds a no-referrer policy while mounted and removes it after', () => {
    window.history.replaceState(null, '', '/reset-password')
    const router = createMemoryRouter([{ path: '/reset-password', element: <ResetPasswordPage /> }], { initialEntries: ['/reset-password'] })
    const view = render(<RouterProvider router={router} />)

    expect(document.head.querySelector('meta[name="referrer"]')).toHaveAttribute('content', 'no-referrer')
    view.unmount()
    expect(document.head.querySelector('meta[name="referrer"]')).toBeNull()
  })
})
