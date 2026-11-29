import { Check } from 'lucide-react'
import { useId } from 'react'
import { Field } from '@/components/ui/Field'
import { cn } from '@/lib/cn'
import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, passwordLength } from '@/lib/auth'
import { PasswordField } from './PasswordField'

/** How long the password is so far. Length is the only rule, so it is the only thing shown. */
export function LengthIndicator({ password }: { password: string }) {
  const state = passwordLength(password)
  const text =
    state === 'short'
      ? `${password.length} / ${PASSWORD_MIN_LENGTH} characters`
      : state === 'ok'
        ? `${password.length} characters, long enough`
        : `${password.length} characters, at most ${PASSWORD_MAX_LENGTH}`
  return (
    <span data-state={state} className={cn('flex items-center gap-1.5', state === 'ok' && 'text-accent', state === 'long' && 'text-danger')}>
      {state === 'ok' ? <Check className="size-3.5" aria-hidden="true" /> : null}
      {text}
    </span>
  )
}

/** Says, as soon as anything is typed in the confirm field, whether it equals the password. */
export function MatchIndicator({ password, confirm }: { password: string; confirm: string }) {
  const match = confirm === password
  return (
    <span aria-live="polite" className={cn('block', match ? 'text-accent' : 'text-danger')}>
      {confirm ? (match ? 'Passwords match' : 'Passwords do not match') : null}
    </span>
  )
}

interface NewPasswordFieldsProps {
  password: string
  confirm: string
  onPasswordChange: (value: string) => void
  onConfirmChange: (value: string) => void
  passwordError?: string | null
  confirmError?: string | null
  disabled?: boolean
  passwordLabel?: string
  confirmLabel?: string
  autoFocus?: boolean
}

/** A new password and its confirmation, each with a show/hide button and live feedback while typing. */
export function NewPasswordFields({
  password,
  confirm,
  onPasswordChange,
  onConfirmChange,
  passwordError = null,
  confirmError = null,
  disabled,
  passwordLabel = 'Password',
  confirmLabel = 'Confirm password',
  autoFocus,
}: NewPasswordFieldsProps) {
  const passwordId = useId()
  const confirmId = useId()
  return (
    <>
      <Field label={passwordLabel} htmlFor={passwordId} error={passwordError} hint={<LengthIndicator password={password} />}>
        <PasswordField
          id={passwordId}
          name="new-password"
          autoComplete="new-password"
          autoFocus={autoFocus}
          value={password}
          onChange={(event) => onPasswordChange(event.target.value)}
          aria-invalid={passwordError ? true : undefined}
          disabled={disabled}
        />
      </Field>
      <Field label={confirmLabel} htmlFor={confirmId} error={confirmError} hint={<MatchIndicator password={password} confirm={confirm} />}>
        <PasswordField
          id={confirmId}
          name="confirm-new-password"
          autoComplete="new-password"
          value={confirm}
          onChange={(event) => onConfirmChange(event.target.value)}
          aria-invalid={confirmError ? true : undefined}
          disabled={disabled}
        />
      </Field>
    </>
  )
}
