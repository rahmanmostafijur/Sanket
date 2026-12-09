import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { useSession } from '@/stores/session'
import ContactPage from './ContactPage'

const VALID = { name: 'Ada Lovelace', email: 'ada@example.com', subject: 'A question', message: 'Hello, I have a question about a job.' }

function renderContact(): void {
  render(<RouterProvider router={createMemoryRouter([{ path: '/', element: <ContactPage /> }])} />)
}

function respond(status: number, body: unknown, headers: Record<string, string> = {}): void {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(status === 204 ? null : JSON.stringify(body), { status, headers })))
}

/** Fills the fields by pasting. Typing a value a character at a time costs a key event round
 * trip each (about 12 ms in jsdom, and with the default delay a 15 ms timer tick on Windows on
 * top), which put a test of about 75 characters past its 5 s limit when the whole suite ran
 * at once. Typing is kept where the test is about typing. */
async function fill(values: Partial<typeof VALID> = VALID): Promise<void> {
  const user = userEvent.setup({ delay: null })
  const fields: [keyof typeof VALID, string][] = [['name', 'Name'], ['email', 'Email'], ['subject', 'Subject'], ['message', 'Message']]
  for (const [key, label] of fields) {
    const value = values[key]
    if (!value) continue
    await user.click(screen.getByLabelText(label))
    await user.paste(value)
  }
}

async function send(): Promise<void> {
  await userEvent.setup({ delay: null }).click(screen.getByRole('button', { name: 'Send message' }))
}

function sentBody(): Record<string, string> {
  const [, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
  return JSON.parse(init.body as string) as Record<string, string>
}

beforeEach(() => {
  window.localStorage.clear()
  window.sessionStorage.clear()
  useSession.setState({ activeProfileId: null, token: null })
})

afterEach(() => vi.unstubAllGlobals())

describe('ContactPage', () => {
  it('sends the trimmed fields and the honeypot as JSON without needing a credential', async () => {
    respond(201, { message: 'ok' })
    renderContact()

    await fill({ ...VALID, name: '  Ada Lovelace  ' })
    await send()

    expect(await screen.findByText('Thank you. Your message was sent.')).toBeInTheDocument()
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/contact')
    expect(init.method).toBe('POST')
    expect((init.headers as Record<string, string>).Authorization).toBeUndefined()
    expect(sentBody()).toEqual({ ...VALID, website: '' })
  })

  it('replaces the form with a thank-you and lets the visitor write another message', async () => {
    respond(201, { message: 'ok' })
    renderContact()
    await fill()
    await send()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Send another message' }))

    expect(screen.getByLabelText('Name')).toHaveValue('')
    expect(screen.queryByText('Thank you. Your message was sent.')).not.toBeInTheDocument()
  })

  it('has a honeypot named website that people cannot reach but a bot still fills', async () => {
    respond(201, { message: 'ok' })
    const { container } = render(<RouterProvider router={createMemoryRouter([{ path: '/', element: <ContactPage /> }])} />)
    const honeypot = container.querySelector<HTMLInputElement>('input[name="website"]')

    expect(honeypot).not.toBeNull()
    expect(honeypot).toHaveAttribute('tabindex', '-1')
    expect(honeypot).toHaveAttribute('autocomplete', 'off')
    const wrapper = honeypot?.closest('[aria-hidden="true"]') as HTMLElement
    expect(wrapper).not.toBeNull()
    expect(wrapper).toHaveStyle({ position: 'absolute', left: '-10000px' })
    expect(wrapper.style.display).not.toBe('none')

    await fill()
    await userEvent.setup().type(honeypot as HTMLInputElement, 'https://spam.example')
    await send()
    await screen.findByText('Thank you. Your message was sent.')
    expect(sentBody().website).toBe('https://spam.example')
  })

  it('checks every field first, shows inline errors, focuses the first invalid one and sends nothing', async () => {
    respond(201, { message: 'ok' })
    renderContact()

    await fill({ name: 'Ada', email: 'not an email', subject: 'Hi', message: 'short' })
    await send()

    expect(await screen.findByText('Enter a valid email address, like name@example.com.')).toBeInTheDocument()
    expect(screen.getByText('Write at least 10 characters.')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveFocus()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('treats blank, whitespace-only fields as empty', async () => {
    renderContact()

    await userEvent.setup().type(screen.getByLabelText('Name'), '   ')
    await send()

    expect(await screen.findByText('Enter your name.')).toBeInTheDocument()
    expect(screen.getByText('Enter a subject.')).toBeInTheDocument()
    expect(screen.getByLabelText('Name')).toHaveFocus()
  })

  it('counts the characters of the message as they are typed', async () => {
    renderContact()

    expect(screen.getByText('0 / 5000')).toBeInTheDocument()
    await userEvent.setup().type(screen.getByLabelText('Message'), 'abcde')

    expect(screen.getByText(/^5 \/ 5000/)).toBeInTheDocument()
  })

  it('puts a 422 on the fields the API names', async () => {
    respond(422, {
      error: {
        code: 'validation_error',
        message: 'the request is invalid',
        details: [{ loc: ['body', 'subject'], msg: 'too long', type: 'string_too_long' }],
      },
    })
    renderContact()
    await fill()

    await send()

    expect(await screen.findByText('Enter a subject, up to 150 characters.')).toBeInTheDocument()
    expect(screen.getByLabelText('Subject')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText('Subject')).toHaveFocus()
  })

  it('shows a general error for a 422 that names no field', async () => {
    respond(422, { error: { code: 'validation_error', message: 'the request is invalid', details: [] } })
    renderContact()
    await fill()

    await send()

    expect(await screen.findByRole('alert')).toHaveTextContent('The message could not be sent. Please try again.')
  })

  it('says how many minutes to wait after a 429', async () => {
    respond(429, { error: { code: 'rate_limited', message: 'slow down' } }, { 'Retry-After': '600' })
    renderContact()
    await fill()

    await send()

    expect(await screen.findByRole('alert')).toHaveTextContent('Too many messages. Try again in about 10 minutes.')
  })

  it('says the message could not be sent when the network fails, and keeps what was typed', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('offline'))))
    renderContact()
    await fill()

    await send()

    expect(await screen.findByRole('alert')).toHaveTextContent('The message could not be sent. Please try again.')
    expect(screen.getByLabelText('Message')).toHaveValue(VALID.message)
  })

  it('disables the button while sending so a double click sends once', async () => {
    let finish: (response: Response) => void = () => undefined
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((resolve) => { finish = resolve })))
    renderContact()
    await fill()
    const user = userEvent.setup({ delay: null })
    const button = screen.getByRole('button', { name: 'Send message' })

    await user.dblClick(button)

    expect(screen.getByRole('button', { name: 'Sending…' })).toBeDisabled()
    expect(fetch).toHaveBeenCalledTimes(1)
    finish(new Response(JSON.stringify({ message: 'ok' }), { status: 201 }))
    await waitFor(() => expect(screen.getByText('Thank you. Your message was sent.')).toBeInTheDocument())
  })
})
