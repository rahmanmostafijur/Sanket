import { ApiError, errorMessage } from '@/api/client'
import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, retrySeconds } from '@/lib/auth'

export const WRONG_CREDENTIALS = 'Incorrect email or password.'
export const EMAIL_TAKEN = 'An account with this email already exists.'
export const COMMON_PASSWORD = 'Choose a less common password.'
export const INVALID_LINK = 'This link is invalid or has expired.'
export const WRONG_CURRENT_PASSWORD = 'Your current password is incorrect.'
const INVALID_EMAIL = 'Enter a valid email address, like name@example.com.'
const INVALID_PASSWORD = `Use between ${PASSWORD_MIN_LENGTH} and ${PASSWORD_MAX_LENGTH} characters.`
const ACCOUNTS_OFF = 'Email sign-in is not available on this Sanket service.'
const COULD_NOT_REACH = 'Could not reach Sanket. Check your connection and try again.'
const PASSWORD_FIELDS: ReadonlySet<string | number | undefined> = new Set(['password', 'new_password'])

/** What went wrong with a sign-in or sign-up request, split into the field it belongs to. */
export interface AuthFailure {
  form: string | null
  email: string | null
  password: string | null
  /** The email already has an account: the page offers a link to sign in. */
  emailTaken: boolean
}

const NONE: AuthFailure = { form: null, email: null, password: null, emailTaken: false }

/** Seconds-to-wait message for a 429, from its `Retry-After` when the server sent one. */
export function tooManyAttempts(retryAfterMs: number | null): string {
  const seconds = retrySeconds(retryAfterMs)
  if (seconds === null) return 'Too many attempts. Try again in a moment.'
  return `Too many attempts. Try again in ${seconds} second${seconds === 1 ? '' : 's'}.`
}

/** The problem a 422 reports about a password field, or null when it is about something else. */
export function passwordFieldProblem(error: unknown): string | null {
  if (!(error instanceof ApiError) || error.status !== 422) return null
  const details = error.details.filter((detail) => PASSWORD_FIELDS.has(detail.loc?.[detail.loc.length - 1]))
  if (details.length === 0) return null
  return details.some((detail) => /common/i.test(detail.msg ?? '')) ? COMMON_PASSWORD : INVALID_PASSWORD
}

function validationFailure(error: ApiError): AuthFailure {
  const fields = new Set(error.details.map((detail) => detail.loc?.[detail.loc.length - 1]))
  const email = fields.has('email') ? INVALID_EMAIL : null
  const password = passwordFieldProblem(error)
  return { ...NONE, email, password, form: email || password ? null : error.message }
}

/** Maps a failed sign-in or sign-up to messages. A wrong email and a wrong password read the same. */
export function authFailure(error: unknown): AuthFailure {
  if (!(error instanceof ApiError)) return { ...NONE, form: errorMessage(error) }
  if (error.status === 401) return { ...NONE, form: WRONG_CREDENTIALS }
  if (error.status === 409) return { ...NONE, email: EMAIL_TAKEN, emailTaken: true }
  if (error.status === 429) return { ...NONE, form: tooManyAttempts(error.retryAfterMs) }
  if (error.status === 422) return validationFailure(error)
  if (error.status === 404 && !error.isUnavailable) return { ...NONE, form: ACCOUNTS_OFF }
  return { ...NONE, form: errorMessage(error) }
}

/**
 * The message to show for a failed reset-link request, or null when the page should show its usual
 * confirmation. Only answers that cannot depend on whether the email has an account are shown as
 * errors; any other server failure reads exactly like success so the page never gives that away.
 */
export function forgotPasswordProblem(error: unknown): string | null {
  if (!(error instanceof ApiError)) return COULD_NOT_REACH
  if (error.isUnavailable) return COULD_NOT_REACH
  if (error.status === 429) return tooManyAttempts(error.retryAfterMs)
  if (error.status === 422) return INVALID_EMAIL
  return null
}

/** What went wrong with a password reset: the link, the new password, or the request as a whole. */
export interface ResetFailure {
  form: string | null
  password: string | null
  /** The link is invalid, expired or already used: the page offers to request a new one. */
  invalidLink: boolean
}

export function resetFailure(error: unknown): ResetFailure {
  const none: ResetFailure = { form: null, password: null, invalidLink: false }
  if (error instanceof ApiError && error.status === 400) return { ...none, invalidLink: true }
  if (error instanceof ApiError && error.status === 429) return { ...none, form: tooManyAttempts(error.retryAfterMs) }
  const password = passwordFieldProblem(error)
  if (password) return { ...none, password }
  return { ...none, form: errorMessage(error) }
}

/** What went wrong with a password change, split into the field it belongs to. */
export interface ChangeFailure {
  form: string | null
  current: string | null
  password: string | null
}

export function changePasswordFailure(error: unknown): ChangeFailure {
  const none: ChangeFailure = { form: null, current: null, password: null }
  if (error instanceof ApiError && error.status === 400) return { ...none, current: WRONG_CURRENT_PASSWORD }
  if (error instanceof ApiError && error.status === 429) return { ...none, form: tooManyAttempts(error.retryAfterMs) }
  const password = passwordFieldProblem(error)
  if (password) return { ...none, password }
  return { ...none, form: errorMessage(error) }
}
