import { ApiError } from '@/api/client'
import { contactFailure, contactProblems, firstProblemField, tooManyMessages, trimmedValues, waitMinutes } from './contactForm'

const VALID = { name: 'Ada', email: 'ada@example.com', subject: 'Hello', message: 'A message of enough length.' }

describe('contactProblems', () => {
  it('accepts values at the limits, judged after trimming', () => {
    expect(contactProblems({ name: ` ${'n'.repeat(100)} `, email: 'a@b.co', subject: 's'.repeat(150), message: 'm'.repeat(5000) })).toEqual({})
    expect(contactProblems({ ...VALID, message: `  ${'m'.repeat(9)}  ` })).toEqual({ message: 'Write at least 10 characters.' })
  })

  it('rejects values over the limits', () => {
    const problems = contactProblems({ ...VALID, name: 'n'.repeat(101), subject: 's'.repeat(151), message: 'm'.repeat(5001) })

    expect(Object.keys(problems)).toEqual(['name', 'subject', 'message'])
  })

  it('names the first invalid field in page order', () => {
    expect(firstProblemField(contactProblems({ ...VALID, email: 'x', message: '' }))).toBe('email')
    expect(firstProblemField({})).toBeNull()
  })

  it('trims what is sent', () => {
    expect(trimmedValues({ name: ' a ', email: ' b ', subject: ' c ', message: ' d ' })).toEqual({ name: 'a', email: 'b', subject: 'c', message: 'd' })
  })
})

describe('waiting', () => {
  it('rounds up to whole minutes, at least one', () => {
    expect(waitMinutes(null)).toBeNull()
    expect(waitMinutes(1000)).toBe(1)
    expect(waitMinutes(61_000)).toBe(2)
  })

  it('words the wait', () => {
    expect(tooManyMessages(60_000)).toBe('Too many messages. Try again in about 1 minute.')
    expect(tooManyMessages(180_000)).toBe('Too many messages. Try again in about 3 minutes.')
    expect(tooManyMessages(null)).toBe('Too many messages. Try again in a few minutes.')
  })
})

describe('contactFailure', () => {
  it('ignores a 422 detail that names no contact field', () => {
    const error = new ApiError(422, 'validation_error', 'bad', null, null, [{ loc: ['body'], msg: 'x' }])

    expect(contactFailure(error)).toEqual({ form: 'The message could not be sent. Please try again.', fields: {} })
  })

  it('maps fields named by a 422 and not the honeypot', () => {
    const error = new ApiError(422, 'validation_error', 'bad', null, null, [{ loc: ['body', 'email'] }, { loc: ['body', 'website'] }])

    expect(contactFailure(error)).toEqual({ form: null, fields: { email: 'Enter a valid email address, like name@example.com.' } })
  })
})
