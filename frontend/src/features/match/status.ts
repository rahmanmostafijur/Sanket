import type { Profile } from '@/api/types'

/** How often the profiles are read again while one is still being scored. */
export const PREPARING_POLL_MS = 4000

export const PREPARING_NOTE = 'Scoring the jobs we already have. This takes a moment.'
export const LIMITED_NOTE = 'Matching on skills and keywords only for now because the embedding service is unavailable. Results improve automatically.'

export function isPreparing(profile: Pick<Profile, 'matching_status'> | null | undefined): boolean {
  return profile?.matching_status === 'preparing'
}

/** The refetch interval for the profiles query: poll while any profile is preparing, else not at all. */
export function profilesRefetchInterval(profiles: readonly Pick<Profile, 'matching_status'>[] | undefined): number | false {
  return profiles?.some(isPreparing) ? PREPARING_POLL_MS : false
}
