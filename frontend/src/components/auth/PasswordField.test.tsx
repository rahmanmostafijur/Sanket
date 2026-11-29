import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { PasswordField } from './PasswordField'

function renderField(onSubmit = vi.fn()) {
  render(
    <form onSubmit={onSubmit}>
      <label htmlFor="pw">Password</label>
      <PasswordField id="pw" name="password" autoComplete="current-password" />
    </form>,
  )
  return { input: screen.getByLabelText('Password') as HTMLInputElement, onSubmit }
}

describe('PasswordField', () => {
  it('hides the password by default and names the button "Show password"', () => {
    const { input } = renderField()

    expect(input).toHaveAttribute('type', 'password')
    const toggle = screen.getByRole('button', { name: 'Show password' })
    expect(toggle).toHaveAttribute('type', 'button')
    expect(toggle).toHaveAttribute('aria-pressed', 'false')
  })

  it('shows and hides the password with a click and keeps what was typed', async () => {
    const user = userEvent.setup()
    const { input } = renderField()
    await user.type(input, 'hunter2 hunter2')

    await user.click(screen.getByRole('button', { name: 'Show password' }))
    expect(input).toHaveAttribute('type', 'text')
    expect(input).toHaveValue('hunter2 hunter2')
    expect(screen.getByRole('button', { name: 'Hide password' })).toHaveAttribute('aria-pressed', 'true')

    await user.click(screen.getByRole('button', { name: 'Hide password' }))
    expect(input).toHaveAttribute('type', 'password')
  })

  it.each([['{Enter}'], [' ']])('toggles from the keyboard with %j', async (key) => {
    const user = userEvent.setup()
    const { input, onSubmit } = renderField()

    await user.tab()
    await user.tab()
    expect(screen.getByRole('button', { name: 'Show password' })).toHaveFocus()
    await user.keyboard(key)

    expect(input).toHaveAttribute('type', 'text')
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('never blocks paste', async () => {
    const user = userEvent.setup()
    const { input } = renderField()

    expect(fireEvent.paste(input, { clipboardData: { getData: () => 'pasted secret' } })).toBe(true)
    await user.click(input)
    await user.paste('another pasted secret')
    expect(input).toHaveValue('another pasted secret')
  })

  it('passes the autocomplete and name through', () => {
    const { input } = renderField()

    expect(input).toHaveAttribute('autocomplete', 'current-password')
    expect(input).toHaveAttribute('name', 'password')
  })
})
