import { makeProfile } from '@/test/fixtures'
import {
  isDelayed,
  isPreparing,
  POLL_GIVE_UP_MS,
  POLL_MAX_MS,
  POLL_START_MS,
  pollDelay,
  profilesRefetchInterval,
  restartProfilePolling,
} from './status'

const preparing = makeProfile({ id: 2, matching_status: 'preparing' })
const ready = makeProfile({ id: 1 })

describe('profile matching status', () => {
  it('knows a preparing profile from the others', () => {
    expect(isPreparing(makeProfile({ matching_status: 'preparing' }))).toBe(true)
    expect(isPreparing(makeProfile({ matching_status: 'limited' }))).toBe(false)
    expect(isPreparing(makeProfile({ matching_status: 'ready' }))).toBe(false)
    expect(isPreparing(makeProfile({ matching_status: 'delayed' }))).toBe(false)
    expect(isPreparing(null)).toBe(false)
  })

  it('knows a delayed profile from the others', () => {
    expect(isDelayed(makeProfile({ matching_status: 'delayed' }))).toBe(true)
    expect(isDelayed(makeProfile({ matching_status: 'preparing' }))).toBe(false)
    expect(isDelayed(undefined)).toBe(false)
  })
})

describe('the wait between two reads', () => {
  it('starts at 4 seconds, grows, and never passes 30 seconds', () => {
    const waits = Array.from({ length: 10 }, (_, attempt) => pollDelay(attempt))

    expect(waits[0]).toBe(POLL_START_MS)
    expect(POLL_START_MS).toBe(4000)
    expect(waits.slice(0, 5)).toEqual([4000, 6000, 9000, 13_500, 20_250])
    expect(waits.slice(5)).toEqual([30_000, 30_000, 30_000, 30_000, 30_000])
    expect(POLL_MAX_MS).toBe(30_000)
    expect(waits).toEqual([...waits].sort((a, b) => a - b))
  })
})

describe('polling the profiles', () => {
  it('backs off while a profile is preparing', () => {
    const owner = {}
    const waits = [1, 2, 3, 4, 5, 6, 7].map((read) => profilesRefetchInterval([ready, preparing], owner, read, read * 1000))

    expect(waits).toEqual([4000, 6000, 9000, 13_500, 20_250, 30_000, 30_000])
  })

  it('gives the same wait however often it is asked about one read', () => {
    const owner = {}

    const asked = [1, 1, 1, 2, 2].map((read) => profilesRefetchInterval([preparing], owner, read, 0))

    expect(asked).toEqual([4000, 4000, 4000, 6000, 6000])
  })

  it('does not poll when no profile is preparing, delayed ones included', () => {
    const owner = {}

    expect(profilesRefetchInterval([ready, makeProfile({ id: 3, matching_status: 'limited' })], owner, 1)).toBe(false)
    expect(profilesRefetchInterval([makeProfile({ matching_status: 'delayed' })], owner, 1)).toBe(false)
    expect(profilesRefetchInterval([], owner, 1)).toBe(false)
    expect(profilesRefetchInterval(undefined, owner, 1)).toBe(false)
  })

  it('stops ten minutes after it began, and stays stopped', () => {
    const owner = {}
    profilesRefetchInterval([preparing], owner, 1, 0)

    expect(profilesRefetchInterval([preparing], owner, 2, POLL_GIVE_UP_MS - 1)).toBe(POLL_START_MS * 1.5)
    expect(profilesRefetchInterval([preparing], owner, 3, POLL_GIVE_UP_MS)).toBe(false)
    expect(profilesRefetchInterval([preparing], owner, 4, POLL_GIVE_UP_MS + 60_000)).toBe(false)
    expect(POLL_GIVE_UP_MS).toBe(10 * 60 * 1000)
  })

  it('begins again, from 4 seconds, after it was restarted', () => {
    const owner = {}
    profilesRefetchInterval([preparing], owner, 1, 0)
    expect(profilesRefetchInterval([preparing], owner, 9, POLL_GIVE_UP_MS)).toBe(false)

    restartProfilePolling(owner, 9, POLL_GIVE_UP_MS + 500)

    expect(profilesRefetchInterval([preparing], owner, 9, POLL_GIVE_UP_MS + 600)).toBe(POLL_START_MS) // while the new read runs
    expect(profilesRefetchInterval([preparing], owner, 10, POLL_GIVE_UP_MS + 1000)).toBe(POLL_START_MS) // when it is done
    expect(profilesRefetchInterval([preparing], owner, 11, POLL_GIVE_UP_MS + 5000)).toBe(pollDelay(1))
  })

  it('begins again when a profile is done and another one starts preparing', () => {
    const owner = {}
    profilesRefetchInterval([preparing], owner, 1, 0)
    profilesRefetchInterval([preparing], owner, 2, 5000)
    profilesRefetchInterval([ready], owner, 3, 6000)

    expect(profilesRefetchInterval([preparing], owner, 4, 7000)).toBe(POLL_START_MS)
  })

  it('keeps a separate run for each owner', () => {
    const first = {}
    const second = {}
    profilesRefetchInterval([preparing], first, 1, 0)
    profilesRefetchInterval([preparing], first, 2, 1000)

    expect(profilesRefetchInterval([preparing], second, 1, 2000)).toBe(POLL_START_MS)
  })
})
