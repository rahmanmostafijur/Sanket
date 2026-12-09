import { CircleCheck, Send } from 'lucide-react'
import { useId, useRef, useState, type FormEvent } from 'react'
import { sendContactMessage } from '@/api/contact'
import { FormError } from '@/components/auth/AuthCard'
import { Button } from '@/components/ui/Button'
import { Field, Input, Textarea } from '@/components/ui/Field'
import { cn } from '@/lib/cn'
import { focusField } from '@/pages/career/focusField'
import { useApiConfig } from '@/stores/session'
import {
  CONTACT_LIMITS,
  contactFailure,
  contactProblems,
  EMPTY_CONTACT,
  firstProblemField,
  trimmedValues,
  type ContactValues,
  type FieldProblems,
} from './contactForm'
import { ReadingPage } from './ReadingPage'

/** Off-screen, not hidden with display:none, so a bot that fills every field still fills this one. */
const HONEYPOT_STYLE = { position: 'absolute', left: '-10000px', top: 'auto', width: '1px', height: '1px', overflow: 'hidden' } as const

function Honeypot({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <div aria-hidden="true" style={HONEYPOT_STYLE}>
      <label>
        Website
        <input type="text" name="website" tabIndex={-1} autoComplete="off" value={value} onChange={(event) => onChange(event.target.value)} />
      </label>
    </div>
  )
}

function MessageCount({ length }: { length: number }) {
  const { min, max } = CONTACT_LIMITS.message
  const outOfRange = length > max
  return (
    <p className={cn('text-right text-caption tabular', outOfRange ? 'text-danger' : 'text-subtle')}>
      {length} / {max}
      {length > 0 && length < min ? ` (at least ${min})` : ''}
    </p>
  )
}

function Sent({ onAgain }: { onAgain: () => void }) {
  return (
    <div role="status" className="rounded-[var(--radius-card)] border border-line bg-surface p-6 text-center">
      <CircleCheck className="mx-auto size-8 text-accent" aria-hidden />
      <p className="mt-3 text-subhead font-semibold text-fg">Thank you. Your message was sent.</p>
      <Button className="mt-5" onClick={onAgain}>Send another message</Button>
    </div>
  )
}

function ContactForm({ onSent }: { onSent: () => void }) {
  const config = useApiConfig()
  const formRef = useRef<HTMLFormElement>(null)
  const sending = useRef(false)
  const [values, setValues] = useState<ContactValues>(EMPTY_CONTACT)
  const [website, setWebsite] = useState('')
  const [problems, setProblems] = useState<FieldProblems>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const ids = { name: useId(), email: useId(), subject: useId(), message: useId() }

  const edit = (field: keyof ContactValues, value: string) => {
    setValues((previous) => ({ ...previous, [field]: value }))
    setProblems((previous) => ({ ...previous, [field]: undefined }))
  }

  const send = async () => {
    sending.current = true
    setPending(true)
    setFormError(null)
    try {
      await sendContactMessage(config, { ...trimmedValues(values), website })
      onSent()
    } catch (error: unknown) {
      const failure = contactFailure(error)
      setProblems(failure.fields)
      setFormError(failure.form)
      focusField(formRef.current, firstProblemField(failure.fields))
    } finally {
      sending.current = false
      setPending(false)
    }
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (sending.current) return
    const found = contactProblems(values)
    setProblems(found)
    const first = firstProblemField(found)
    if (first) {
      focusField(formRef.current, first)
      return
    }
    void send()
  }

  return (
    <form ref={formRef} onSubmit={submit} noValidate className="relative space-y-4 rounded-[var(--radius-card)] border border-line bg-surface p-5 sm:p-6">
      <Field label="Name" htmlFor={ids.name} error={problems.name} fieldKey="name">
        <Input id={ids.name} name="name" autoComplete="name" value={values.name} onChange={(event) => edit('name', event.target.value)} aria-invalid={problems.name ? true : undefined} readOnly={pending} />
      </Field>
      <Field label="Email" htmlFor={ids.email} error={problems.email} fieldKey="email">
        <Input id={ids.email} name="email" type="email" autoComplete="email" inputMode="email" spellCheck={false} value={values.email} onChange={(event) => edit('email', event.target.value)} aria-invalid={problems.email ? true : undefined} readOnly={pending} />
      </Field>
      <Field label="Subject" htmlFor={ids.subject} error={problems.subject} fieldKey="subject">
        <Input id={ids.subject} name="subject" autoComplete="off" value={values.subject} onChange={(event) => edit('subject', event.target.value)} aria-invalid={problems.subject ? true : undefined} readOnly={pending} />
      </Field>
      <Field label="Message" htmlFor={ids.message} error={problems.message} fieldKey="message">
        <Textarea id={ids.message} name="message" rows={6} value={values.message} onChange={(event) => edit('message', event.target.value)} aria-invalid={problems.message ? true : undefined} readOnly={pending} />
        <MessageCount length={values.message.length} />
      </Field>
      <Honeypot value={website} onChange={setWebsite} />
      {formError ? <FormError>{formError}</FormError> : null}
      <Button type="submit" variant="primary" disabled={pending}>
        <Send /> {pending ? 'Sending…' : 'Send message'}
      </Button>
    </form>
  )
}

export default function ContactPage() {
  const [sent, setSent] = useState(false)
  return (
    <ReadingPage title="Contact" intro="Questions, corrections or privacy requests: write here and the message goes to the person who runs Sanket. Include an email address if you want an answer.">
      {sent ? <Sent onAgain={() => setSent(false)} /> : <ContactForm onSent={() => setSent(true)} />}
    </ReadingPage>
  )
}
