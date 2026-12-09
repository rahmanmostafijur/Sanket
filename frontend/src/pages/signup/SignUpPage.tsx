import { UserRoundPlus } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { signUp } from '@/api/endpoints'
import { AuthCard, FormError } from '@/components/auth/AuthCard'
import { NewPasswordFields } from '@/components/auth/NewPasswordFields'
import { Button } from '@/components/ui/Button'
import { Field, Input } from '@/components/ui/Field'
import { AFTER_AUTH_PATH, destinationFrom, emailProblem, fromState, passwordProblem, SIGN_IN_PATH } from '@/lib/auth'
import { authFailure, type AuthFailure } from '@/lib/authErrors'
import { markFreshSignUp } from '@/lib/onboarding'
import { DEFAULT_API_BASE, useSession } from '@/stores/session'

interface FieldProblems {
  email: string | null
  password: string | null
  confirm: string | null
}

const NO_PROBLEMS: FieldProblems = { email: null, password: null, confirm: null }
const NO_FAILURE: AuthFailure = { form: null, email: null, password: null, emailTaken: false }

function checkInput(email: string, password: string, confirm: string): FieldProblems {
  const mismatch = confirm !== password ? 'The passwords do not match.' : null
  return {
    email: emailProblem(email),
    password: passwordProblem(password),
    confirm: confirm ? mismatch : 'Enter the password again.',
  }
}

function hasProblem(problems: FieldProblems): boolean {
  return Boolean(problems.email || problems.password || problems.confirm)
}

export default function SignUpPage() {
  const token = useSession((s) => s.token)
  const setToken = useSession((s) => s.setToken)
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [server, setServer] = useState<AuthFailure>(NO_FAILURE)
  const [submitted, setSubmitted] = useState(false)
  const [pending, setPending] = useState(false)
  const emailId = useId()

  if (token) return <Navigate to={destinationFrom(location.state, AFTER_AUTH_PATH)} replace />

  // After the first attempt every field is re-checked on each keystroke, so a fixed problem clears at once.
  const found = submitted ? checkInput(email, password, confirm) : NO_PROBLEMS
  // What the server said stays until the field it is about is edited.
  const emailError = found.email ?? server.email
  const passwordError = found.password ?? server.password

  const editEmail = (value: string) => {
    setEmail(value)
    setServer((current) => ({ ...current, email: null, emailTaken: false }))
  }
  const editPassword = (value: string) => {
    setPassword(value)
    setServer((current) => ({ ...current, password: null }))
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (pending) return
    setSubmitted(true)
    if (hasProblem(checkInput(email, password, confirm))) return
    setServer(NO_FAILURE)
    setPending(true)
    try {
      const session = await signUp({ baseUrl: DEFAULT_API_BASE, token: null }, { email: email.trim(), password })
      // Signed in straight away: the token is the account's session, and Overview greets the new account.
      markFreshSignUp()
      setToken(session.access_token)
    } catch (error: unknown) {
      setServer(authFailure(error))
      setPending(false)
    }
  }

  return (
    <AuthCard
      title="Create your account"
      description="Save jobs and get matches scored against your own profile."
      footer={
        <p>
          Already have an account?{' '}
          <Link to={SIGN_IN_PATH} state={fromState(location.state)} className="tap-target font-medium text-accent hover:underline">
            Sign in
          </Link>
        </p>
      }
    >
      <form onSubmit={(event) => void submit(event)} noValidate className="space-y-4">
        <Field label="Email" htmlFor={emailId} error={emailError}>
          <Input
            id={emailId}
            name="email"
            type="email"
            autoComplete="email"
            inputMode="email"
            spellCheck={false}
            autoFocus
            value={email}
            onChange={(event) => editEmail(event.target.value)}
            aria-invalid={emailError ? true : undefined}
            disabled={pending}
          />
        </Field>
        {server.emailTaken ? (
          <p className="-mt-2 text-[12.5px] text-muted">
            <Link to={SIGN_IN_PATH} state={fromState(location.state)} className="tap-target font-medium text-accent hover:underline">
              Sign in instead
            </Link>
          </p>
        ) : null}
        <NewPasswordFields
          password={password}
          confirm={confirm}
          onPasswordChange={editPassword}
          onConfirmChange={setConfirm}
          passwordError={passwordError}
          confirmError={found.confirm}
          disabled={pending}
        />
        {server.form ? <FormError>{server.form}</FormError> : null}
        <Button type="submit" variant="primary" size="lg" className="w-full" disabled={pending}>
          <UserRoundPlus /> {pending ? 'Creating account…' : 'Create account'}
        </Button>
      </form>
    </AuthCard>
  )
}
