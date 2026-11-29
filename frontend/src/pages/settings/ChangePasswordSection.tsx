import { KeyRound } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { changePassword } from '@/api/endpoints'
import { FormError } from '@/components/auth/AuthCard'
import { NewPasswordFields } from '@/components/auth/NewPasswordFields'
import { PasswordField } from '@/components/auth/PasswordField'
import { Button } from '@/components/ui/Button'
import { Field } from '@/components/ui/Field'
import { Card } from '@/components/ui/primitives'
import { passwordProblem } from '@/lib/auth'
import { changePasswordFailure, type ChangeFailure } from '@/lib/authErrors'
import { describeIdentity } from '@/lib/identity'
import { useApiConfig, useSession } from '@/stores/session'
import { toast } from '@/stores/toasts'

const NO_FAILURE: ChangeFailure = { form: null, current: null, password: null }

interface Problems {
  current: string | null
  password: string | null
  confirm: string | null
}

const NO_PROBLEMS: Problems = { current: null, password: null, confirm: null }

function checkInput(current: string, password: string, confirm: string): Problems {
  return {
    current: current ? null : 'Enter your current password.',
    password: passwordProblem(password),
    confirm: confirm ? (confirm === password ? null : 'The passwords do not match.') : 'Enter the new password again.',
  }
}

function hasProblem(problems: Problems): boolean {
  return Boolean(problems.current || problems.password || problems.confirm)
}

function ChangePasswordForm() {
  const config = useApiConfig()
  const setToken = useSession((s) => s.setToken)
  const [current, setCurrent] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [failure, setFailure] = useState<ChangeFailure>(NO_FAILURE)
  const [pending, setPending] = useState(false)
  const currentId = useId()

  const found = submitted ? checkInput(current, password, confirm) : NO_PROBLEMS
  const currentError = found.current ?? failure.current
  const passwordError = found.password ?? failure.password

  const editCurrent = (value: string) => {
    setCurrent(value)
    setFailure((previous) => ({ ...previous, current: null }))
  }
  const editPassword = (value: string) => {
    setPassword(value)
    setFailure((previous) => ({ ...previous, password: null }))
  }

  const clear = () => {
    setCurrent('')
    setPassword('')
    setConfirm('')
    setSubmitted(false)
    setFailure(NO_FAILURE)
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (pending) return
    setSubmitted(true)
    if (hasProblem(checkInput(current, password, confirm))) return
    setFailure(NO_FAILURE)
    setPending(true)
    try {
      const session = await changePassword(config, current, password)
      // Every earlier token stops working, so this browser carries on with the one just issued.
      setToken(session.access_token)
      clear()
      toast({ tone: 'success', title: 'Password changed', description: 'Other devices are signed out.' })
    } catch (error: unknown) {
      setFailure(changePasswordFailure(error))
    } finally {
      setPending(false)
    }
  }

  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="mt-4 max-w-sm space-y-4">
      <Field label="Current password" htmlFor={currentId} error={currentError}>
        <PasswordField
          id={currentId}
          name="current-password"
          autoComplete="current-password"
          value={current}
          onChange={(event) => editCurrent(event.target.value)}
          aria-invalid={currentError ? true : undefined}
          disabled={pending}
        />
      </Field>
      <NewPasswordFields
        password={password}
        confirm={confirm}
        onPasswordChange={editPassword}
        onConfirmChange={setConfirm}
        passwordError={passwordError}
        confirmError={found.confirm}
        passwordLabel="New password"
        confirmLabel="Confirm new password"
        disabled={pending}
      />
      {failure.form ? <FormError>{failure.form}</FormError> : null}
      <Button type="submit" variant="primary" disabled={pending}>
        <KeyRound /> {pending ? 'Changing…' : 'Change password'}
      </Button>
    </form>
  )
}

/** Change the account's password. Shown only for an email and password session, never for an API key. */
export function ChangePasswordSection() {
  const token = useSession((s) => s.token)
  if (describeIdentity(token).kind !== 'jwt') return null
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-[16px] font-semibold text-fg">Change password</h2>
      <p className="mt-1 text-[13.5px] text-muted">Choose a new password for your account. Your other devices are signed out.</p>
      <ChangePasswordForm />
    </Card>
  )
}
