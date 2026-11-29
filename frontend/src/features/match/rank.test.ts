import { makeMatch } from '@/test/fixtures'
import { compareMatches, compareOptionalMatches, rankMatches } from './rank'

const ids = (matches: readonly { id: number }[]) => matches.map((m) => m.id)

describe('compareMatches', () => {
  it('puts more matched required skills first, whatever the score', () => {
    const covered = makeMatch({ id: 1, score: 0.5, required_matched: 3, required_total: 3 })
    const strongButPartial = makeMatch({ id: 2, score: 0.95, required_matched: 2, required_total: 3 })

    expect(ids(rankMatches([strongButPartial, covered]))).toEqual([1, 2])
  })

  it('orders equal coverage by score, highest first', () => {
    const low = makeMatch({ id: 1, score: 0.6, required_matched: 2 })
    const high = makeMatch({ id: 2, score: 0.9, required_matched: 2 })

    expect(ids(rankMatches([low, high]))).toEqual([2, 1])
  })

  it('orders equal coverage and score by newest first', () => {
    const older = makeMatch({ id: 1, created_at: '2026-11-01T10:00:00Z' })
    const newer = makeMatch({ id: 2, created_at: '2026-11-10T10:00:00Z' })

    expect(ids(rankMatches([older, newer]))).toEqual([2, 1])
  })

  it('breaks a full tie by id so the order is stable', () => {
    const a = makeMatch({ id: 1 })
    const b = makeMatch({ id: 2 })

    expect(ids(rankMatches([a, b]))).toEqual([2, 1])
    expect(ids(rankMatches([b, a]))).toEqual([2, 1])
  })

  it('treats profiles without required skills as all tied on coverage, so score decides', () => {
    const a = makeMatch({ id: 1, score: 0.4 })
    const b = makeMatch({ id: 2, score: 0.8 })

    expect(compareMatches(a, b)).toBeGreaterThan(0)
  })

  it('does not change the list it was given', () => {
    const input = [makeMatch({ id: 1, score: 0.1 }), makeMatch({ id: 2, score: 0.9 })]

    rankMatches(input)

    expect(ids(input)).toEqual([1, 2])
  })
})

describe('compareOptionalMatches', () => {
  it('ranks a job with a match above one without', () => {
    const match = makeMatch({ id: 1 })

    expect(compareOptionalMatches(match, undefined)).toBeLessThan(0)
    expect(compareOptionalMatches(undefined, match)).toBeGreaterThan(0)
    expect(compareOptionalMatches(undefined, undefined)).toBe(0)
  })

  it('uses the shared order when both have a match', () => {
    const better = makeMatch({ id: 1, required_matched: 2 })
    const worse = makeMatch({ id: 2, required_matched: 1, score: 0.99 })

    expect(compareOptionalMatches(better, worse)).toBeLessThan(0)
  })
})
