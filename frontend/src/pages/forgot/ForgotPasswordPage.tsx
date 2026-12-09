import { MailCheck, Send } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { forgotPassword } from '@/api/endpoints'
import { AuthCard, FormError } from '@/components/auth/AuthCard'
import { Button } from '@/components/ui/Button'
import { Field, Input } from '@/components/ui/Field'
import { useNoReferrer } from '@/hooks/useNoReferrer'
import { emailProblem, fromState, SIGN_IN_PATH } from '@/lib/auth'
import { forgotPasswordProblem } from '@/lib/authErrors'
import { DEFAULT_API_BASE } from '@/stores/session'

const RESET_LINK_SENT = 'If an account exists for this email, a link to reset the password is on its way.'

export default function ForgotPasswordPage() {
  useNoReferrer()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [emailError, setEmailError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [sent, setSent] = useState(false)
  const [pending, setPending] = useState(false)
  const emailId = useId()

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (pending) return
    const problem = emailProblem(email)
    setEmailError(problem)
    setFormError(null)
    if (problem) return
    setPending(true)
    try {
      await forgotPassword({ baseUrl: DEFAULT_API_BASE, token: null }, email.trim())
      setSent(true)
    } catch (error: unknown) {
      const message = forgotPasswordProblem(error)
      // An answer that could depend on the account reads exactly like success.
      if (message === null) setSent(true)
      else setFormError(message)
    } finally {
      setPending(false)
    }
  }

  return (
    <AuthCard
      title="Reset your password"
      description="Enter your email and we will send a link to choose a new password."
      footer={
        <p>
          Remembered it?{' '}
          <Link to={SIGN_IN_PATH} state={fromState(location.state)} rel="noreferrer" className="tap-target font-medium text-accent hover:underline">
            Sign in
          </Link>
        </p>
      }
    >
      {sent ? (
        <div role="status" className="flex items-start gap-3 rounded-[10px] border border-accent/30 bg-accent/[0.07] px-3.5 py-3 text-[13.5px] leading-relaxed text-fg-2">
          <MailCheck className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden="true" />
          <p>{RESET_LINK_SENT}</p>
        </div>
      ) : (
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
              onChange={(event) => setEmail(event.target.value)}
              aria-invalid={emailError ? true : undefined}
              disabled={pending}
            />
          </Field>
          {formError ? <FormError>{formError}</FormError> : null}
          <Button type="submit" variant="primary" size="lg" className="w-full" disabled={pending}>
            <Send /> {pending ? 'Sending…' : 'Send reset link'}
          </Button>
        </form>
      )}
    </AuthCard>
  )
}
