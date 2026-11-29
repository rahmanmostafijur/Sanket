import { ApiError } from '@/api/client'
import { tooManyAttempts } from '@/lib/authErrors'

export const WRONG_PASSWORD = 'The password is incorrect.'
export const DELETE_FAILED = 'The account could not be deleted. Please try again.'

export interface DeleteFailure {
  password: string | null
  form: string | null
}

/** What went wrong deleting the account: a wrong password belongs on that field, anything else is general. */
export function deleteAccountFailure(error: unknown): DeleteFailure {
  if (error instanceof ApiError && error.status === 400) return { password: WRONG_PASSWORD, form: null }
  if (error instanceof ApiError && error.status === 429) return { password: null, form: tooManyAttempts(error.retryAfterMs) }
  return { password: null, form: DELETE_FAILED }
}
