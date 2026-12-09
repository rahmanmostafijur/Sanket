import { CircleCheck, KeyRound } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { resetPassword } from '@/api/endpoints'
import { AuthCard, FormError } from '@/components/auth/AuthCard'
import { NewPasswordFields } from '@/components/auth/NewPasswordFields'
import { Button } from '@/components/ui/Button'
import { useNoReferrer } from '@/hooks/useNoReferrer'
import { FORGOT_PASSWORD_PATH, passwordProblem, SIGN_IN_PATH } from '@/lib/auth'
import { INVALID_LINK, resetFailure, type ResetFailure } from '@/lib/authErrors'
import { DEFAULT_API_BASE } from '@/stores/session'
import { scrubAddressBar, tokenFromHash } from './resetToken'

const NO_FAILURE: ResetFailure = { form: null, password: null, invalidLink: false }

function checkInput(password: string, confirm: string): { password: string | null; confirm: string | null } {
  return {
    password: passwordProblem(password),
    confirm: confirm ? (confirm === password ? null : 'The passwords do not match.') : 'Enter the password again.',
  }
}

function InvalidLink() {
  return (
    <div className="space-y-4">
      <FormError>{INVALID_LINK}</FormError>
      <Link to={FORGOT_PASSWORD_PATH} rel="noreferrer" className="tap-target block text-center text-[13.5px] font-medium text-accent hover:underline">
        Request a new link
      </Link>
    </div>
  )
}

function Done() {
  const navigate = useNavigate()
  return (
    <div className="space-y-4">
      <div role="status" className="flex items-start gap-3 rounded-[10px] border border-accent/30 bg-accent/[0.07] px-3.5 py-3 text-[13.5px] leading-relaxed text-fg-2">
        <CircleCheck className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden="true" />
        <p>Your password has been changed. Sign in with the new password.</p>
      </div>
      <Button variant="primary" size="lg" className="w-full" onClick={() => navigate(SIGN_IN_PATH)}>
        Sign in
      </Button>
    </div>
  )
}

export default function ResetPasswordPage() {
  useNoReferrer()
  const location = useLocation()
  // The token lives in this state only. It is read once, then removed from the address bar.
  const [token] = useState(() => tokenFromHash(location.hash))
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [failure, setFailure] = useState<ResetFailure>(NO_FAILURE)
  const [pending, setPending] = useState(false)
  const [done, setDone] = useState(false)

  useEffect(() => {
    scrubAddressBar()
  }, [])

  const found = submitted ? checkInput(password, confirm) : { password: null, confirm: null }
  const passwordError = found.password ?? failure.password

  const editPassword = (value: string) => {
    setPassword(value)
    setFailure((current) => ({ ...current, password: null }))
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (pending || token === null) return
    setSubmitted(true)
    const problems = checkInput(password, confirm)
    if (problems.password || problems.confirm) return
    setFailure(NO_FAILURE)
    setPending(true)
    try {
      await resetPassword({ baseUrl: DEFAULT_API_BASE, token: null }, token, password)
      setDone(true)
    } catch (error: unknown) {
      setFailure(resetFailure(error))
      setPending(false)
    }
  }

  return (
    <AuthCard
      title={done ? 'Password changed' : 'Choose a new password'}
      description={done ? undefined : 'Pick a password you have not used before. Length is what counts.'}
      footer={
        done ? undefined : (
          <p>
            <Link to={SIGN_IN_PATH} rel="noreferrer" className="tap-target font-medium text-accent hover:underline">
              Back to sign in
            </Link>
          </p>
        )
      }
    >
      {done ? (
        <Done />
      ) : token === null || failure.invalidLink ? (
        <InvalidLink />
      ) : (
        <form onSubmit={(event) => void submit(event)} noValidate className="space-y-4">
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
            autoFocus
          />
          {failure.form ? <FormError>{failure.form}</FormError> : null}
          <Button type="submit" variant="primary" size="lg" className="w-full" disabled={pending}>
            <KeyRound /> {pending ? 'Saving…' : 'Set new password'}
          </Button>
        </form>
      )}
    </AuthCard>
  )
}
