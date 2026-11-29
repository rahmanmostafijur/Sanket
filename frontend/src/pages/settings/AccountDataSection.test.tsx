import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { setUnauthorizedHandler } from '@/api/client'
import { useJobRegistry } from '@/stores/jobRegistry'
import { usePreferences } from '@/stores/preferences'
import { useSession } from '@/stores/session'
import { useToasts } from '@/stores/toasts'
import { AccountDataSection } from './AccountDataSection'

const TOKEN = `h.${btoa(JSON.stringify({ email: 'ada@example.com' }))}.s`
const PASSWORD = 'correct horse battery'
const EXPORT = { account: { email: 'ada@example.com' }, saved_jobs: [] }

function renderSection(): { client: QueryClient; router: ReturnType<typeof createMemoryRouter> } {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createMemoryRouter(
    [
      { path: '/settings', element: <AccountDataSection /> },
      { path: '/signin', element: <p>Sign-in page</p> },
    ],
    { initialEntries: ['/settings'] },
  )
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { client, router }
}

function respond(status: number, body: unknown, headers: Record<string, string> = {}): void {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(status === 204 ? null : JSON.stringify(body), { status, headers })))
}

async function openDeleteDialog(): Promise<HTMLElement> {
  await userEvent.setup().click(screen.getByRole('button', { name: 'Delete my account' }))
  return screen.findByRole('dialog')
}

async function confirmDeletion(dialog: HTMLElement, password = PASSWORD): Promise<void> {
  const user = userEvent.setup()
  await user.type(within(dialog).getByLabelText('Password'), password)
  await user.click(within(dialog).getByLabelText('I understand this cannot be undone'))
  await user.click(within(dialog).getByRole('button', { name: 'Delete my account' }))
}

beforeEach(() => {
  window.localStorage.clear()
  window.sessionStorage.clear()
  useSession.setState({ activeProfileId: 7, token: TOKEN })
  useToasts.setState({ toasts: [] })
  Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:export'), revokeObjectURL: vi.fn() })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
  setUnauthorizedHandler(null)
})

describe('AccountDataSection visibility', () => {
  it('shows both controls for an email and password session', () => {
    respond(200, {})
    renderSection()

    expect(screen.getByRole('button', { name: 'Export my data' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Delete my account' })).toBeInTheDocument()
  })

  it.each([['an API key', 'plain-api-key'], ['no credential', null]])('is hidden for %s', (_label, token) => {
    useSession.setState({ token })
    renderSection()

    expect(screen.queryByText('Your data')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Export my data' })).not.toBeInTheDocument()
  })
})

describe('export', () => {
  it('asks the API with the credential, downloads a dated JSON file and releases the object URL', async () => {
    respond(200, EXPORT)
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)
    renderSection()

    await userEvent.setup().click(screen.getByRole('button', { name: 'Export my data' }))

    await waitFor(() => expect(useToasts.getState().toasts[0]).toMatchObject({ tone: 'success', title: 'Your data was exported' }))
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/account/export')
    expect((init.headers as Record<string, string>).Authorization).toBe(`Bearer ${TOKEN}`)
    const blob = vi.mocked(URL.createObjectURL).mock.calls[0]?.[0] as Blob
    expect(blob.type).toBe('application/json')
    expect(JSON.parse(await blob.text())).toEqual(EXPORT)
    const link = click.mock.contexts[0] as HTMLAnchorElement
    expect(link.download).toMatch(/^sanket-export-\d{8}\.json$/)
    expect(link.href).toBe('blob:export')
    await waitFor(() => expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:export'))
    click.mockRestore()
  })

  it('toasts an error and downloads nothing when the export fails', async () => {
    respond(500, { error: { code: 'internal', message: 'The export failed.' } })
    renderSection()

    await userEvent.setup().click(screen.getByRole('button', { name: 'Export my data' }))

    await waitFor(() => expect(useToasts.getState().toasts[0]).toMatchObject({ tone: 'error', title: 'Could not export your data' }))
    expect(URL.createObjectURL).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Export my data' })).toBeEnabled()
  })
})

describe('delete my account', () => {
  it('keeps the confirm button disabled until the password and the checkbox are both filled', async () => {
    renderSection()
    const dialog = await openDeleteDialog()
    const confirm = within(dialog).getByRole('button', { name: 'Delete my account' })
    const user = userEvent.setup()

    expect(confirm).toBeDisabled()
    await user.type(within(dialog).getByLabelText('Password'), PASSWORD)
    expect(confirm).toBeDisabled()
    await user.click(within(dialog).getByLabelText('I understand this cannot be undone'))
    expect(confirm).toBeEnabled()
    await user.clear(within(dialog).getByLabelText('Password'))
    expect(confirm).toBeDisabled()
  })

  it('explains what is removed and uses the current-password autocomplete', async () => {
    renderSection()
    const dialog = await openDeleteDialog()

    expect(dialog).toHaveTextContent('your career profile and all its sections')
    expect(dialog).toHaveTextContent('matching profiles')
    expect(dialog).toHaveTextContent('saved jobs')
    expect(dialog).toHaveTextContent('cannot be undone')
    expect(within(dialog).getByLabelText('Password')).toHaveAttribute('autocomplete', 'current-password')
  })

  it('shows a wrong password inline and keeps the session', async () => {
    respond(400, { error: { code: 'bad_request', message: 'wrong password' } })
    renderSection()
    const dialog = await openDeleteDialog()

    await confirmDeletion(dialog)

    expect(await within(dialog).findByText('The password is incorrect.')).toBeInTheDocument()
    expect(within(dialog).getByLabelText('Password')).toHaveAttribute('aria-invalid', 'true')
    expect(useSession.getState().token).toBe(TOKEN)
  })

  it('says how long to wait when rate limited', async () => {
    respond(429, { error: { code: 'rate_limited', message: 'slow down' } }, { 'Retry-After': '30' })
    renderSection()
    const dialog = await openDeleteDialog()

    await confirmDeletion(dialog)

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('Too many attempts. Try again in 30 seconds.')
    expect(useSession.getState().token).toBe(TOKEN)
  })

  it('shows a general error for any other failure', async () => {
    respond(500, { error: { code: 'internal', message: 'boom' } })
    renderSection()
    const dialog = await openDeleteDialog()

    await confirmDeletion(dialog)

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('The account could not be deleted. Please try again.')
  })

  it('sends the password, forgets everything this browser holds, goes to sign-in and says the account was deleted', async () => {
    respond(204, null)
    window.localStorage.setItem('sanket.onboarding', 'show')
    usePreferences.setState({ recentSearches: ['rust'] })
    useJobRegistry.setState({ jobs: { '1': { job_id: 1 } as never } })
    const { client, router } = renderSection()
    client.setQueryData(['me'], { email: 'ada@example.com' })
    const dialog = await openDeleteDialog()

    await confirmDeletion(dialog)

    await waitFor(() => expect(router.state.location.pathname).toBe('/signin'))
    expect(screen.getByText('Sign-in page')).toBeInTheDocument()
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/account')
    expect(init.method).toBe('DELETE')
    expect(JSON.parse(init.body as string)).toEqual({ password: PASSWORD })
    expect((init.headers as Record<string, string>).Authorization).toBe(`Bearer ${TOKEN}`)
    expect(useSession.getState()).toMatchObject({ token: null, activeProfileId: null })
    expect(window.sessionStorage.getItem('sanket.token')).toBeNull()
    expect(client.getQueryData(['me'])).toBeUndefined()
    expect(usePreferences.getState().recentSearches).toEqual([])
    expect(useJobRegistry.getState().jobs).toEqual({})
    expect(window.localStorage.getItem('sanket.onboarding')).toBeNull()
    expect(useToasts.getState().toasts[0]).toMatchObject({ tone: 'success', title: 'Your account was deleted.' })
  })
})
