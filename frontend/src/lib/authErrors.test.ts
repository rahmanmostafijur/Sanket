import { ApiError } from '@/api/client'
import { authFailure, changePasswordFailure, forgotPasswordProblem, passwordFieldProblem, resetFailure } from './authErrors'

const commonPassword = (field: string) =>
  new ApiError(422, 'validation_error', 'invalid', null, null, [{ loc: ['body', field], msg: 'choose a less common password', type: 'value_error' }])

describe('passwordFieldProblem', () => {
  it('names a refused common password', () => {
    expect(passwordFieldProblem(commonPassword('password'))).toBe('Choose a less common password.')
    expect(passwordFieldProblem(commonPassword('new_password'))).toBe('Choose a less common password.')
  })

  it('falls back to the length message for any other password problem', () => {
    const error = new ApiError(422, 'validation_error', 'invalid', null, null, [{ loc: ['body', 'password'], msg: 'too short', type: 'x' }])
    expect(passwordFieldProblem(error)).toBe('Use between 12 and 128 characters.')
  })

  it('ignores other errors and other fields', () => {
    expect(passwordFieldProblem(new ApiError(500, 'x', 'boom'))).toBeNull()
    expect(passwordFieldProblem(commonPassword('email'))).toBeNull()
    expect(passwordFieldProblem(new Error('x'))).toBeNull()
  })
})

describe('authFailure', () => {
  it('maps a common password on sign-up to the password field', () => {
    expect(authFailure(commonPassword('password'))).toMatchObject({ password: 'Choose a less common password.', form: null })
  })
})

describe('forgotPasswordProblem', () => {
  it('shows a rate limit with its wait time and a malformed email', () => {
    expect(forgotPasswordProblem(new ApiError(429, 'rate_limited', 'x', null, 5000))).toBe('Too many attempts. Try again in 5 seconds.')
    expect(forgotPasswordProblem(new ApiError(422, 'validation_error', 'x'))).toBe('Enter a valid email address, like name@example.com.')
  })

  it('reports an unreachable service', () => {
    expect(forgotPasswordProblem(new ApiError(0, 'network_error', 'x'))).toMatch(/Could not reach Sanket/)
  })

  it('returns null, meaning the usual confirmation, for any other server answer', () => {
    expect(forgotPasswordProblem(new ApiError(500, 'internal_error', 'x'))).toBeNull()
    expect(forgotPasswordProblem(new ApiError(502, 'bad_gateway', 'x'))).toBeNull()
  })
})

describe('resetFailure', () => {
  it('flags an invalid link on a 400', () => {
    expect(resetFailure(new ApiError(400, 'bad_request', 'x'))).toMatchObject({ invalidLink: true })
  })

  it('maps a policy error to the password and a rate limit to the form', () => {
    expect(resetFailure(commonPassword('password')).password).toBe('Choose a less common password.')
    expect(resetFailure(new ApiError(429, 'rate_limited', 'x')).form).toMatch(/Too many attempts/)
  })
})

describe('changePasswordFailure', () => {
  it('puts a 400 on the current password field', () => {
    expect(changePasswordFailure(new ApiError(400, 'bad_request', 'x')).current).toBe('Your current password is incorrect.')
  })

  it('puts a policy error on the new password', () => {
    expect(changePasswordFailure(commonPassword('new_password')).password).toBe('Choose a less common password.')
  })
})
