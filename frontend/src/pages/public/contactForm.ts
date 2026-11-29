import { ApiError } from '@/api/client'
import { emailProblem } from '@/lib/auth'

export const CONTACT_LIMITS = {
  name: { min: 1, max: 100 },
  subject: { min: 1, max: 150 },
  message: { min: 10, max: 5000 },
} as const

export const SEND_FAILED = 'The message could not be sent. Please try again.'

export type ContactField = 'name' | 'email' | 'subject' | 'message'
export const CONTACT_FIELDS: readonly ContactField[] = ['name', 'email', 'subject', 'message']

export interface ContactValues {
  name: string
  email: string
  subject: string
  message: string
}

export type FieldProblems = Partial<Record<ContactField, string>>

export const EMPTY_CONTACT: ContactValues = { name: '', email: '', subject: '', message: '' }

const FIELD_PROBLEMS: Record<ContactField, string> = {
  name: 'Enter your name, up to 100 characters.',
  email: 'Enter a valid email address, like name@example.com.',
  subject: 'Enter a subject, up to 150 characters.',
  message: 'Write a message of 10 to 5000 characters.',
}

function textProblem(value: string, label: string, limits: { min: number; max: number }, shortMessage: string): string | null {
  const length = value.trim().length
  if (length < limits.min) return shortMessage
  return length > limits.max ? `Use at most ${limits.max} characters for the ${label}.` : null
}

/** The values as they are sent: each one trimmed. */
export function trimmedValues(values: ContactValues): ContactValues {
  return { name: values.name.trim(), email: values.email.trim(), subject: values.subject.trim(), message: values.message.trim() }
}

/** Problems with what was typed, by field. Empty when the message can be sent. Values are judged trimmed. */
export function contactProblems(values: ContactValues): FieldProblems {
  const found: Record<ContactField, string | null> = {
    name: textProblem(values.name, 'name', CONTACT_LIMITS.name, 'Enter your name.'),
    email: emailProblem(values.email),
    subject: textProblem(values.subject, 'subject', CONTACT_LIMITS.subject, 'Enter a subject.'),
    message: textProblem(values.message, 'message', CONTACT_LIMITS.message, `Write at least ${CONTACT_LIMITS.message.min} characters.`),
  }
  return Object.fromEntries(CONTACT_FIELDS.flatMap((field) => (found[field] ? [[field, found[field]]] : []))) as FieldProblems
}

/** The first field with a problem, in page order, so focus can go there. */
export function firstProblemField(problems: FieldProblems): ContactField | null {
  return CONTACT_FIELDS.find((field) => problems[field]) ?? null
}

/** How long to wait, in whole minutes (at least one), from a `Retry-After` in milliseconds. */
export function waitMinutes(retryAfterMs: number | null): number | null {
  return retryAfterMs === null ? null : Math.max(1, Math.ceil(retryAfterMs / 60_000))
}

export function tooManyMessages(retryAfterMs: number | null): string {
  const minutes = waitMinutes(retryAfterMs)
  if (minutes === null) return 'Too many messages. Try again in a few minutes.'
  return `Too many messages. Try again in about ${minutes} minute${minutes === 1 ? '' : 's'}.`
}

export interface ContactFailure {
  form: string | null
  fields: FieldProblems
}

function isContactField(value: unknown): value is ContactField {
  return typeof value === 'string' && (CONTACT_FIELDS as readonly string[]).includes(value)
}

function fieldFailures(error: ApiError): FieldProblems {
  const named = error.details.map((detail) => detail.loc?.[detail.loc.length - 1]).filter(isContactField)
  return Object.fromEntries(named.map((field) => [field, FIELD_PROBLEMS[field]])) as FieldProblems
}

/** What went wrong with a send: a field the API named, a wait, or a general failure. */
export function contactFailure(error: unknown): ContactFailure {
  if (error instanceof ApiError && error.status === 429) return { form: tooManyMessages(error.retryAfterMs), fields: {} }
  if (error instanceof ApiError && error.status === 422) {
    const fields = fieldFailures(error)
    if (Object.keys(fields).length > 0) return { form: null, fields }
  }
  return { form: SEND_FAILED, fields: {} }
}
