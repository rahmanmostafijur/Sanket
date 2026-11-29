import { describe, expect, it } from 'vitest'
import { destinationFrom, isAuthPath, passwordLength, safeAppPath } from './auth'

describe('safeAppPath', () => {
  it.each([
    ['/', '/'],
    ['/saved', '/saved'],
    ['/jobs/7?tab=skills#top', '/jobs/7?tab=skills#top'],
    ['/profile/personal', '/profile/personal'],
    ['/redirect?next=https://example.com', '/redirect?next=https://example.com'],
  ])('keeps the in-app path %s', (input, expected) => {
    expect(safeAppPath(input)).toBe(expected)
  })

  it.each([
    ['//evil.com'],
    ['///evil.com'],
    ['https://evil.com'],
    ['http://evil.com/a'],
    ['javascript:alert(1)'],
    ['data:text/html,x'],
    ['/\\evil.com'],
    ['\\\\evil.com'],
    ['/\t/evil.com'],
    ['/\n/evil.com'],
    ['/a//evil.com'],
    ['/jobs/https://evil.com'],
    [' /saved'],
    ['saved'],
    [''],
    ['/signin'],
    ['/signup?x=1'],
    ['/forgot-password'],
    ['/reset-password#token=abc'],
    ['/SignIn/'],
    [null],
    [42],
    [{ pathname: '/' }],
  ])('rejects %j', (input) => {
    expect(safeAppPath(input)).toBeNull()
  })
})

describe('destinationFrom', () => {
  it('returns to the page the user came from, with its query and fragment', () => {
    const state = { from: { pathname: '/jobs/7', search: '?a=1', hash: '#top' } }
    expect(destinationFrom(state)).toBe('/jobs/7?a=1#top')
  })

  it('goes to the Overview page when there is nothing to return to', () => {
    expect(destinationFrom(undefined)).toBe('/')
    expect(destinationFrom({})).toBe('/')
    expect(destinationFrom({ from: null })).toBe('/')
    expect(destinationFrom({ from: 'not an object' })).toBe('/')
  })

  it.each([
    [{ pathname: '//evil.com' }],
    [{ pathname: 'https://evil.com' }],
    [{ pathname: '/\\evil.com' }],
    [{ pathname: 'javascript:alert(1)' }],
    [{ pathname: '/signin' }],
    [{ pathname: '/signup' }],
    [{ pathname: '/reset-password' }],
    [{ pathname: '/forgot-password' }],
    [{ pathname: '/saved', search: '//evil.com' }],
    [{ pathname: '/saved', hash: 'evil' }],
    [{ pathname: '/saved', search: 5 }],
    [{ search: '?a=1' }],
  ])('ignores the unsafe location %j', (from) => {
    expect(destinationFrom({ from })).toBe('/')
  })

  it('uses the given fallback', () => {
    expect(destinationFrom({ from: { pathname: '//evil.com' } }, '/discover')).toBe('/discover')
  })
})

describe('isAuthPath', () => {
  it.each(['/signin', '/signup', '/forgot-password', '/reset-password', '/reset-password/', '/SignIn'])('treats %s as an auth page', (path) => {
    expect(isAuthPath(path)).toBe(true)
  })

  it.each(['/', '/settings', '/profile', '/signin-help'])('does not treat %s as one', (path) => {
    expect(isAuthPath(path)).toBe(false)
  })
})

describe('passwordLength', () => {
  it('only looks at the length', () => {
    expect(passwordLength('')).toBe('short')
    expect(passwordLength('a'.repeat(11))).toBe('short')
    expect(passwordLength('a'.repeat(12))).toBe('ok')
    expect(passwordLength('a'.repeat(128))).toBe('ok')
    expect(passwordLength('a'.repeat(129))).toBe('long')
  })
})
