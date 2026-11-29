import { describeCoverage } from './coverage'

describe('describeCoverage', () => {
  it('says nothing when the profile has no required skills', () => {
    expect(describeCoverage({ required_matched: 0, required_total: 0, required_missing: [] })).toBeNull()
  })

  it('counts a partial match and lists what is missing', () => {
    expect(describeCoverage({ required_matched: 3, required_total: 5, required_missing: ['Kubernetes', 'Go'] })).toEqual({
      full: false,
      text: 'Matches 3 of 5 required skills',
      missing: ['Kubernetes', 'Go'],
    })
  })

  it('says all when every required skill is there', () => {
    expect(describeCoverage({ required_matched: 5, required_total: 5, required_missing: [] })).toEqual({
      full: true,
      text: 'Matches all 5 required skills',
      missing: [],
    })
  })

  it('words a single required skill naturally', () => {
    expect(describeCoverage({ required_matched: 1, required_total: 1, required_missing: [] })?.text).toBe('Matches the required skill')
    expect(describeCoverage({ required_matched: 0, required_total: 1, required_missing: ['Go'] })?.text).toBe('Matches 0 of 1 required skill')
  })

  it('keeps the matched count within the total', () => {
    expect(describeCoverage({ required_matched: 9, required_total: 2, required_missing: [] })?.text).toBe('Matches all 2 required skills')
  })
})
