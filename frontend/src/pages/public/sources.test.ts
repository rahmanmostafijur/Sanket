import { JOB_SOURCES } from './sources'

const DOCUMENTED = ['Remote OK', 'Remotive', 'We Work Remotely', 'Jobicy', 'Himalayas', 'Greenhouse boards', 'Lever boards', 'Ashby boards', 'JobTech Sweden', 'USAJOBS']

describe('job sources', () => {
  it('lists every documented source', () => {
    for (const name of DOCUMENTED) expect(JOB_SOURCES.some((source) => source.name.startsWith(name))).toBe(true)
    expect(JOB_SOURCES).toHaveLength(DOCUMENTED.length)
  })

  it('gives every source a name, an https link and a description', () => {
    for (const source of JOB_SOURCES) {
      expect(source.name.trim()).not.toBe('')
      expect(source.url).toMatch(/^https:\/\//)
      expect(source.usage.trim()).not.toBe('')
    }
  })

  it('has unique ids', () => {
    expect(new Set(JOB_SOURCES.map((source) => source.id)).size).toBe(JOB_SOURCES.length)
  })

  it('credits Remotive and links to remotive.com', () => {
    const remotive = JOB_SOURCES.find((source) => source.name === 'Remotive')
    expect(remotive?.url).toBe('https://remotive.com')
    expect(remotive?.creditPrefix).toBe('Remote jobs data provided by')
  })
})
