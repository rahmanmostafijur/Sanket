import type { Profile } from '@/api/types'

/** The first wait between two reads of the profiles while one is still being scored. */
export const POLL_START_MS = 4000
/** Each wait is this many times the one before... */
const POLL_GROWTH = 1.5
/** ...until it reaches this. */
export const POLL_MAX_MS = 30_000
/** After this long without the profile being done, reading stops (a retry or a save starts it again). */
export const POLL_GIVE_UP_MS = 10 * 60_000

export const PREPARING_NOTE = 'Scoring the jobs we already have. This takes a moment.'
export const LIMITED_NOTE = 'Matching on skills and keywords only for now because the embedding service is unavailable. Results improve automatically.'
export const STOPPED_NOTE = 'Still preparing. Sanket stopped checking automatically after a while.'
export const DELAYED_NOTE = 'Matching is taking longer than usual. Your profile will be matched when it is ready.'

export function isPreparing(profile: Pick<Profile, 'matching_status'> | null | undefined): boolean {
  return profile?.matching_status === 'preparing'
}

export function isDelayed(profile: Pick<Profile, 'matching_status'> | null | undefined): boolean {
  return profile?.matching_status === 'delayed'
}

/** The wait before read number `attempt` (0 for the first): 4 s, then 6, 9, 13.5, 20, and 30 s from there on. */
export function pollDelay(attempt: number): number {
  return Math.min(POLL_MAX_MS, Math.round(POLL_START_MS * POLL_GROWTH ** attempt))
}

interface PollState {
  startedAt: number
  /** How many reads the query had made when the run began. */
  firstRead: number
}

/** One polling run per query client, so tests and separate clients never share a clock. */
const runs = new WeakMap<object, PollState>()

/**
 * Polling begins again at the shortest wait, with a new ten minutes. Call it when something made a profile "preparing" again, right
 * before the profiles are read again; `readsSoFar` is how many reads the query has made, and that next read counts as the first of the new run.
 */
export function restartProfilePolling(owner: object, readsSoFar: number, now: number = Date.now()): void {
  runs.set(owner, { startedAt: now, firstRead: readsSoFar + 1 })
}

/** Whether the automatic reading of the profiles ran for its ten minutes and stopped, for `owner`. */
export function hasStoppedPolling(owner: object, now: number = Date.now()): boolean {
  const run = runs.get(owner)
  return run !== undefined && now - run.startedAt >= POLL_GIVE_UP_MS
}

/**
 * The refetch interval for the profiles query of `owner`: while any profile is preparing, a wait that grows from 4 to 30 seconds;
 * false when none is, and false once ten minutes have passed since the first wait without it finishing.
 * `reads` is how many reads the query has made; the wait is worked out from it, so asking twice for the same read gives the same answer
 * (the query library asks more than once per read).
 */
export function profilesRefetchInterval(
  profiles: readonly Pick<Profile, 'matching_status'>[] | undefined,
  owner: object,
  reads: number,
  now: number = Date.now(),
): number | false {
  if (!profiles?.some(isPreparing)) {
    runs.delete(owner)
    return false
  }
  const run = runs.get(owner) ?? { startedAt: now, firstRead: reads }
  runs.set(owner, run)
  if (now - run.startedAt >= POLL_GIVE_UP_MS) return false
  return pollDelay(Math.max(0, reads - run.firstRead))
}
