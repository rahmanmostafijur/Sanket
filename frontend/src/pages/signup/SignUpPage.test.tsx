import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { shouldShowOnboarding } from '@/lib/onboarding'
import { useSession } from '@/stores/session'
import SignUpPage from './SignUpPage'

const EMAIL = 'grace@example.com'
const PASSWORD = 'a long enough passphrase'
const ISSUED = { access_token: 'header.payload.signature', token_type: 'bearer', expires_in: 3600, email: EMAIL }

function renderAt(entry: string | { pathname: string; state: unknown } = '/signup') {
  const router = createMemoryRouter(
    [
      { path: '/signup', element: <SignUpPage /> },
      { path: '/signin', element: <p>Sign-in page</p> },
      { path: '/', element: <p>Overview page</p> },
      { path: '/profile', element: <p>Profile page</p> },
      { path: '/jobs/:jobId', element: <p>Job page</p> },
    ],
    { initialEntries: [entry] },
  )
  render(<RouterProvider router={router} />)
  return router
}

function respond(status: number, body: unknown): void {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })))
}

// Pasted, not typed a character at a time: each key costs an event round trip in jsdom, and a
// 15 ms timer tick on Windows with the default delay, which put these tests near their 5 s limit.
async function fill(email: string, password: string, confirm: string): Promise<void> {
  const user = userEvent.setup({ delay: null })
  const fields: [string, string][] = [['Email', email], ['Password', password], ['Confirm password', confirm]]
  for (const [label, value] of fields) {
    if (!value) continue
    await user.click(screen.getByLabelText(label))
    await user.paste(value)
  }
  await user.click(screen.getByRole('button', { name: /create account/i }))
}

beforeEach(() => {
  window.localStorage.clear()
  window.sessionStorage.clear()
  useSession.setState({ activeProfileId: null, token: null })
})

afterEach(() => vi.unstubAllGlobals())

describe('SignUpPage', () => {
  it('shows each problem next to its field and sends nothing', async () => {
    respond(201, ISSUED)
    renderAt()

    await fill('grace@', 'short', 'short')

    expect(await screen.findByText('Enter a valid email address, like name@example.com.')).toBeInTheDocument()
    expect(screen.getByText('Use at least 12 characters.')).toBeInTheDocument()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('asks for matching passwords and clears the message once they match', async () => {
    respond(201, ISSUED)
    renderAt()

    await fill(EMAIL, PASSWORD, `${PASSWORD}!`)

    expect(await screen.findByText('The passwords do not match.')).toBeInTheDocument()
    expect(fetch).not.toHaveBeenCalled()
    await userEvent.setup().type(screen.getByLabelText('Confirm password'), '{Backspace}')
    expect(screen.queryByText('The passwords do not match.')).not.toBeInTheDocument()
  })

  it('creates the account, signs the user in, opens the Overview page and flags the onboarding card', async () => {
    respond(201, ISSUED)
    const router = renderAt()
    expect(shouldShowOnboarding()).toBe(false)

    await fill(EMAIL, PASSWORD, PASSWORD)

    await waitFor(() => expect(router.state.location.pathname).toBe('/'))
    expect(shouldShowOnboarding()).toBe(true)
    expect(useSession.getState().token).toBe(ISSUED.access_token)
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/auth/signup')
    expect(JSON.parse(init.body as string)).toEqual({ email: EMAIL, password: PASSWORD })
  })

  it('returns to the page the user came from after signing up', async () => {
    respond(201, ISSUED)
    const router = renderAt({ pathname: '/signup', state: { from: { pathname: '/jobs/7', search: '', hash: '' } } })

    await fill(EMAIL, PASSWORD, PASSWORD)

    await waitFor(() => expect(router.state.location.pathname).toBe('/jobs/7'))
  })

  it('says when the email already has an account and offers to sign in', async () => {
    respond(409, { error: { code: 'conflict', message: 'an account with this email already exists' } })
    const router = renderAt()

    await fill(EMAIL, PASSWORD, PASSWORD)

    expect(await screen.findByText('An account with this email already exists.')).toBeInTheDocument()
    expect(useSession.getState().token).toBeNull()
    await userEvent.setup().click(screen.getByRole('link', { name: 'Sign in instead' }))
    expect(router.state.location.pathname).toBe('/signin')
  })

  it('puts a server validation error on the field it is about', async () => {
    respond(422, {
      error: { code: 'validation_error', message: 'the request is invalid', details: [{ loc: ['body', 'email'], msg: 'bad', type: 'value_error' }] },
    })
    renderAt()

    await fill(EMAIL, PASSWORD, PASSWORD)

    expect(await screen.findByText('Enter a valid email address, like name@example.com.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create account/i })).toBeEnabled()
  })

  it('does not flag the onboarding card when sign-up fails', async () => {
    respond(409, { error: { code: 'conflict', message: 'an account with this email already exists' } })
    renderAt()

    await fill(EMAIL, PASSWORD, PASSWORD)

    await screen.findByText('An account with this email already exists.')
    expect(shouldShowOnboarding()).toBe(false)
  })

  it('shows the length so far and turns positive at 12 characters without naming composition rules', async () => {
    const user = userEvent.setup()
    renderAt()
    const field = screen.getByLabelText('Password')

    expect(screen.getByText('0 / 12 characters')).toBeInTheDocument()
    await user.type(field, 'abcdefgh')
    expect(screen.getByText('8 / 12 characters')).toHaveAttribute('data-state', 'short')
    await user.type(field, 'ijkl')
    expect(screen.getByText('12 characters, long enough')).toHaveAttribute('data-state', 'ok')
    expect(screen.queryByText(/uppercase|lowercase|symbol|special|number|digit/i)).not.toBeInTheDocument()
  })

  it('says as soon as the confirm field has input whether the passwords match', async () => {
    const user = userEvent.setup()
    renderAt()
    const live = () => document.querySelector('[aria-live="polite"]')
    await user.type(screen.getByLabelText('Password'), PASSWORD)

    expect(live()).toHaveTextContent('')
    await user.type(screen.getByLabelText('Confirm password'), 'a long')
    expect(live()).toHaveTextContent('Passwords do not match')
    await user.clear(screen.getByLabelText('Confirm password'))
    await user.type(screen.getByLabelText('Confirm password'), PASSWORD)
    expect(live()).toHaveTextContent('Passwords match')
  })

  it('shows and hides each password field on its own', async () => {
    const user = userEvent.setup()
    renderAt()

    const [showPassword, showConfirm] = screen.getAllByRole('button', { name: 'Show password' })
    await user.click(showPassword!)

    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text')
    expect(screen.getByLabelText('Confirm password')).toHaveAttribute('type', 'password')
    expect(showConfirm).toHaveAttribute('aria-pressed', 'false')
  })

  it('uses the right autocomplete values', () => {
    renderAt()

    expect(screen.getByLabelText('Email')).toHaveAttribute('autocomplete', 'email')
    expect(screen.getByLabelText('Password')).toHaveAttribute('autocomplete', 'new-password')
    expect(screen.getByLabelText('Confirm password')).toHaveAttribute('autocomplete', 'new-password')
  })

  it('shows the common-password message next to the password field and clears it when the password is edited', async () => {
    respond(422, {
      error: {
        code: 'validation_error',
        message: 'the request is invalid',
        details: [{ loc: ['body', 'password'], msg: 'choose a less common password', type: 'value_error' }],
      },
    })
    renderAt()

    await fill(EMAIL, PASSWORD, PASSWORD)

    expect(await screen.findByText('Choose a less common password.')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toHaveAttribute('aria-invalid', 'true')
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Confirm password'), '{Backspace}')
    expect(screen.getByText('Choose a less common password.')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Password'), 'x')
    expect(screen.queryByText('Choose a less common password.')).not.toBeInTheDocument()
  })

  it('accepts a pasted password', async () => {
    respond(201, ISSUED)
    const user = userEvent.setup()
    const router = renderAt()

    await user.type(screen.getByLabelText('Email'), EMAIL)
    await user.click(screen.getByLabelText('Password'))
    await user.paste(PASSWORD)
    await user.click(screen.getByLabelText('Confirm password'))
    await user.paste(PASSWORD)
    await user.click(screen.getByRole('button', { name: /create account/i }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/'))
  })
})
