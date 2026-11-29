import { makeProfile } from '@/test/fixtures'
import { isPreparing, PREPARING_POLL_MS, profilesRefetchInterval } from './status'

describe('profile matching status', () => {
  it('knows a preparing profile from the others', () => {
    expect(isPreparing(makeProfile({ matching_status: 'preparing' }))).toBe(true)
    expect(isPreparing(makeProfile({ matching_status: 'limited' }))).toBe(false)
    expect(isPreparing(makeProfile({ matching_status: 'ready' }))).toBe(false)
    expect(isPreparing(null)).toBe(false)
  })

  it('polls while any profile is preparing and stops when none is', () => {
    const ready = makeProfile({ id: 1 })
    const preparing = makeProfile({ id: 2, matching_status: 'preparing' })

    expect(profilesRefetchInterval([ready, preparing])).toBe(PREPARING_POLL_MS)
    expect(profilesRefetchInterval([ready, makeProfile({ id: 3, matching_status: 'limited' })])).toBe(false)
    expect(profilesRefetchInterval([])).toBe(false)
    expect(profilesRefetchInterval(undefined)).toBe(false)
  })
})
