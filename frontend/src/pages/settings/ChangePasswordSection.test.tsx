import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { setUnauthorizedHandler } from '@/api/client'
import { useSession } from '@/stores/session'
import { useToasts } from '@/stores/toasts'
import { ChangePasswordSection } from './ChangePasswordSection'

const CURRENT = 'the old passphrase'
const NEXT = 'a brand new passphrase'
const OLD_TOKEN = `h.${btoa(JSON.stringify({ email: 'ada@example.com' }))}.s`
const NEW_TOKEN = `h.${btoa(JSON.stringify({ email: 'ada@example.com', n: 2 }))}.s`
const ISSUED = { access_token: NEW_TOKEN, token_type: 'bearer', expires_in: 3600, email: 'ada@example.com' }

function respond(status: number, body: unknown, headers: Record<string, string> = {}): void {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status, headers })))
}

async function change(current = CURRENT, next = NEXT, confirm = NEXT): Promise<void> {
  const user = userEvent.setup()
  if (current) await user.type(screen.getByLabelText('Current password'), current)
  if (next) await user.type(screen.getByLabelText('New password'), next)
  if (confirm) await user.type(screen.getByLabelText('Confirm new password'), confirm)
  await user.click(screen.getByRole('button', { name: 'Change password' }))
}

beforeEach(() => {
  window.localStorage.clear()
  window.sessionStorage.clear()
  useSession.setState({ activeProfileId: null, token: OLD_TOKEN })
  useToasts.setState({ toasts: [] })
})

afterEach(() => {
  vi.unstubAllGlobals()
  setUnauthorizedHandler(null)
})

describe('ChangePasswordSection', () => {
  it('sends both passwords, replaces the stored token with the new one, toasts and clears the fields', async () => {
    respond(200, ISSUED)
    render(<ChangePasswordSection />)

    await change()

    await waitFor(() => expect(useSession.getState().token).toBe(NEW_TOKEN))
    expect(window.sessionStorage.getItem('sanket.token')).toBe(NEW_TOKEN)
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/auth/change-password')
    expect(JSON.parse(init.body as string)).toEqual({ current_password: CURRENT, new_password: NEXT })
    expect((init.headers as Record<string, string>).Authorization).toBe(`Bearer ${OLD_TOKEN}`)
    expect(useToasts.getState().toasts[0]).toMatchObject({ tone: 'success', title: 'Password changed' })
    expect(screen.getByLabelText('Current password')).toHaveValue('')
    expect(screen.getByLabelText('New password')).toHaveValue('')
    expect(screen.getByLabelText('Confirm new password')).toHaveValue('')
  })

  it('puts a wrong current password on that field and keeps the token', async () => {
    respond(400, { error: { code: 'bad_request', message: 'the current password is incorrect' } })
    render(<ChangePasswordSection />)

    await change()

    expect(await screen.findByText('Your current password is incorrect.')).toBeInTheDocument()
    expect(screen.getByLabelText('Current password')).toHaveAttribute('aria-invalid', 'true')
    expect(useSession.getState().token).toBe(OLD_TOKEN)
  })

  it('shows the common-password message next to the new password', async () => {
    respond(422, {
      error: {
        code: 'validation_error',
        message: 'the request is invalid',
        details: [{ loc: ['body', 'new_password'], msg: 'choose a less common password', type: 'value_error' }],
      },
    })
    render(<ChangePasswordSection />)

    await change()

    expect(await screen.findByText('Choose a less common password.')).toBeInTheDocument()
    expect(useSession.getState().token).toBe(OLD_TOKEN)
  })

  it('says how long to wait when rate limited', async () => {
    respond(429, { error: { code: 'rate_limited', message: 'too many requests' } }, { 'Retry-After': '12' })
    render(<ChangePasswordSection />)

    await change()

    expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts. Try again in 12 seconds.')
  })

  it('checks the fields first and sends nothing when they are not usable', async () => {
    respond(200, ISSUED)
    render(<ChangePasswordSection />)

    await change('', 'short', 'short')

    expect(await screen.findByText('Enter your current password.')).toBeInTheDocument()
    expect(screen.getByText('Use at least 12 characters.')).toBeInTheDocument()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('has a show/hide button on every field and the right autocomplete values', () => {
    render(<ChangePasswordSection />)

    expect(screen.getAllByRole('button', { name: 'Show password' })).toHaveLength(3)
    expect(screen.getByLabelText('Current password')).toHaveAttribute('autocomplete', 'current-password')
    expect(screen.getByLabelText('New password')).toHaveAttribute('autocomplete', 'new-password')
    expect(screen.getByLabelText('Confirm new password')).toHaveAttribute('autocomplete', 'new-password')
  })

  it.each([['an API key', 'plain-api-key'], ['no credential', null]])('is hidden for %s', (_label, token) => {
    useSession.setState({ token })
    render(<ChangePasswordSection />)

    expect(screen.queryByText('Change password')).not.toBeInTheDocument()
  })
})
