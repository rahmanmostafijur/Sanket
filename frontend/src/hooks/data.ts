import {
  type QueryClient,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { ApiError } from '@/api/client'
import type { ApplicationStatus, CvProposal, Job, JobListParams, Match, Profile, ProfileWrite, SavedJobList, SavedJobUpdate, SearchParams } from '@/api/types'
import { apiSource, type DataSource } from '@/data/source'
import { rankMatches } from '@/features/match/rank'
import { hasStoppedPolling, isPreparing, profilesRefetchInterval, restartProfilePolling } from '@/features/match/status'
import { useIsGuest } from '@/lib/auth'
import { useNow } from '@/hooks/useNow'
import { useJobRegistry } from '@/stores/jobRegistry'
import { useLiveFeed } from '@/stores/liveFeed'
import { useApiConfig, useSession } from '@/stores/session'

const SEARCH_PAGE = 20

/** Polling for a preparing profile begins again; the profiles are read again right after. */
function restartPolling(client: QueryClient, key: string): void {
  restartProfilePolling(client, client.getQueryState(['profiles', key])?.dataUpdateCount ?? 0)
}

function fingerprint(text: string | null): string {
  if (!text) return 'anon'
  let value = 0
  for (const char of text) value = (value * 33 + char.charCodeAt(0)) >>> 0
  return value.toString(36)
}

/** The API source and a key that changes whenever the credential does. */
export function useDataSource(): { source: DataSource; key: string } {
  const config = useApiConfig()
  return useMemo(() => ({ source: apiSource(config), key: `${config.baseUrl}|${fingerprint(config.token)}` }), [config])
}

export function useHealth() {
  const { source, key } = useDataSource()
  return useQuery({
    queryKey: ['health', key],
    queryFn: ({ signal }) => source.health(signal).then(() => true),
    retry: 1,
    refetchInterval: 30_000,
  })
}

/**
 * The signed-in account (`GET /me`): its email and the name and headline of its career profile. `data` stays undefined for a credential that is not an
 * account (a 404, never retried) and for a visitor with no token, so callers can treat both
 * as "no account".
 */
export function useMe() {
  const { source, key } = useDataSource()
  const token = useSession((s) => s.token)
  return useQuery({
    queryKey: ['me', key],
    queryFn: ({ signal }) => source.getMe(signal),
    enabled: Boolean(token),
  })
}

/** Reads a CV file into a proposal. Nothing is stored anywhere. */
export function useImportCv() {
  const { source } = useDataSource()
  return useMutation<CvProposal, unknown, File>({ mutationFn: (file) => source.importCv(file) })
}

/** Matches are scored again when a profile's matching status changes, so the lists must be read again. */
function useRefreshMatchesOnStatusChange(profiles: readonly Profile[] | undefined): void {
  const client = useQueryClient()
  const { key } = useDataSource()
  const seen = useRef<ReadonlyMap<number, string>>(new Map())
  useEffect(() => {
    if (!profiles) return
    const changed = profiles.some((profile) => {
      const before = seen.current.get(profile.id)
      return before !== undefined && before !== profile.matching_status
    })
    seen.current = new Map(profiles.map((profile) => [profile.id, profile.matching_status]))
    if (changed) void client.invalidateQueries({ queryKey: ['matches', key] })
  }, [profiles, client, key])
}

export function useProfiles() {
  const { source, key } = useDataSource()
  const guest = useIsGuest()
  const client = useQueryClient()
  // Guests browse public pages and the live feed mounts outside every guard: no profiles without a credential.
  const query = useQuery({
    queryKey: ['profiles', key],
    queryFn: ({ signal }) => source.listProfiles(signal),
    enabled: !guest,
    // Scoring the jobs we already have runs in the background: read again, ever less often, until it is done or ten minutes have passed.
    refetchInterval: (current) => profilesRefetchInterval(current.state.data, client, current.state.dataUpdateCount),
  })
  useRefreshMatchesOnStatusChange(query.data)
  return query
}

/** The profile the app works with: the one picked in the session, else the first active one. */
export function useActiveProfile(): {
  profile: Profile | null
  profiles: Profile[]
  isLoading: boolean
  error: unknown
} {
  const query = useProfiles()
  const pickedId = useSession((s) => s.activeProfileId)
  const profiles = useMemo(() => query.data ?? [], [query.data])
  const profile =
    profiles.find((p) => p.id === pickedId) ?? profiles.find((p) => p.active) ?? profiles[0] ?? null
  return { profile, profiles, isLoading: query.isLoading, error: query.error }
}

/**
 * Active matches of a profile, with the live events received since merged in, in the shared ranking order (features/match/rank.ts).
 * Every job seen is remembered so its detail page can render.
 */
export function useMatches(profileId: number | null | undefined) {
  const { source, key } = useDataSource()
  const guest = useIsGuest()
  const received = useLiveFeed((s) => s.received)
  const remember = useJobRegistry((s) => s.remember)
  const query = useQuery({
    queryKey: ['matches', key, profileId],
    queryFn: ({ signal }) => source.listAllMatches(profileId as number, signal),
    enabled: profileId != null && !guest,
  })
  const matches = useMemo(() => {
    const byId = new Map<number, Match>()
    for (const match of query.data ?? []) byId.set(match.id, match)
    for (const { event } of received) if (event.status === 'active') byId.set(event.id, event)
    return rankMatches([...byId.values()].filter((m) => m.status === 'active'))
  }, [query.data, received])
  useEffect(() => {
    remember(matches.flatMap((match) => (match.job ? [match.job] : [])))
  }, [matches, remember])
  return { ...query, matches }
}

/** Best match per job id, to show a real match score next to search results. */
export function useMatchIndex(profileId: number | null | undefined): Map<number, Match> {
  const { matches } = useMatches(profileId)
  return useMemo(() => {
    const index = new Map<number, Match>()
    for (const match of matches) if (!index.has(match.job_id)) index.set(match.job_id, match)
    return index
  }, [matches])
}

export type SearchQuery = Omit<SearchParams, 'limit' | 'offset'>

export function useSearch(params: SearchQuery) {
  const { source, key } = useDataSource()
  const remember = useJobRegistry((s) => s.remember)
  const query = useInfiniteQuery({
    queryKey: ['search', key, params],
    queryFn: ({ pageParam, signal }: { pageParam: number; signal: AbortSignal }) =>
      source.search({ ...params, limit: SEARCH_PAGE, offset: pageParam }, signal),
    initialPageParam: 0,
    getNextPageParam: (last) => (last.has_more ? last.offset + last.limit : undefined),
    enabled: params.q.trim().length > 0,
    placeholderData: (previous) => previous,
  })
  useEffect(() => {
    const items = query.data?.pages.flatMap((page) => page.items) ?? []
    remember(items)
  }, [query.data, remember])
  return query
}

export type JobListQuery = Omit<JobListParams, 'limit' | 'offset'>

/** Listed jobs without a query (`GET /jobs`), paged like search. */
export function useJobList(params: JobListQuery, enabled = true) {
  const { source, key } = useDataSource()
  const remember = useJobRegistry((s) => s.remember)
  const query = useInfiniteQuery({
    queryKey: ['jobs', key, params],
    queryFn: ({ pageParam, signal }: { pageParam: number; signal: AbortSignal }) =>
      source.listJobs({ ...params, limit: SEARCH_PAGE, offset: pageParam }, signal),
    initialPageParam: 0,
    getNextPageParam: (last) => (last.has_more ? last.offset + last.limit : undefined),
    enabled,
    placeholderData: (previous) => previous,
  })
  useEffect(() => {
    remember(query.data?.pages.flatMap((page) => page.items) ?? [])
  }, [query.data, remember])
  return query
}

/** How many listed jobs pass `params` (`GET /jobs` with one item; its `total` counts them all). */
export function useJobTotal(params: JobListQuery, enabled = true) {
  const { source, key } = useDataSource()
  return useQuery({
    queryKey: ['jobs-total', key, params],
    queryFn: ({ signal }) => source.listJobs({ ...params, limit: 1, offset: 0 }, signal).then((page) => page.total),
    enabled,
  })
}

/** A 404 with the API's error envelope: the job does not exist or is no longer listed. */
export function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404 && !error.isUnavailable
}

/** One job with its description and every listing (`GET /jobs/{id}`). */
export function useJobDetail(jobId: number) {
  const { source, key } = useDataSource()
  return useQuery({
    queryKey: ['job', key, jobId],
    queryFn: ({ signal }) => source.getJob(jobId, signal),
    enabled: Number.isInteger(jobId) && jobId > 0,
  })
}

/** A saved job, as the server lists it. */
export interface SavedEntry {
  jobId: number
  /** null when the job was removed after it was saved. */
  job: Job | null
  savedAt: string
  status: ApplicationStatus
  appliedOn: string | null
  note: string | null
}

function useSavedQuery() {
  const { source, key } = useDataSource()
  const queryKey = useMemo(() => ['saved-jobs', key] as const, [key])
  const guest = useIsGuest()
  const query = useQuery({
    queryKey,
    queryFn: ({ signal }) => source.listSavedJobs(signal),
    // Saved jobs belong to an account: a guest has none and must not trigger a 401.
    enabled: !guest,
  })
  return { source, queryKey, query }
}

/** Saved jobs, newest first as the server returns them. */
export function useSavedJobs(): {
  entries: SavedEntry[]
  isLoading: boolean
  error: unknown
  refetch: () => void
} {
  const { query } = useSavedQuery()
  const entries = useMemo<SavedEntry[]>(
    () =>
      (query.data?.items ?? []).map((item) => ({
        jobId: item.job_id,
        job: item.job,
        savedAt: item.saved_at,
        status: item.status,
        appliedOn: item.applied_on,
        note: item.note,
      })),
    [query.data],
  )
  return {
    entries,
    isLoading: query.isLoading,
    error: query.error,
    refetch: () => void query.refetch(),
  }
}

export function useIsSaved(jobId: number): boolean {
  const { entries } = useSavedJobs()
  return entries.some((entry) => entry.jobId === jobId)
}

interface SaveInput {
  jobId: number
  job: Job | null
  save: boolean
}

/** Saves or removes a job on the server, with an optimistic update that is rolled back on failure. */
export function useSetSaved() {
  const { source, queryKey } = useSavedQuery()
  const client = useQueryClient()
  const mutation = useMutation({
    mutationFn: async ({ jobId, save }: SaveInput) => {
      if (save) await source.saveJob(jobId)
      else await source.unsaveJob(jobId)
    },
    onMutate: async ({ jobId, job, save }: SaveInput) => {
      await client.cancelQueries({ queryKey })
      const previous = client.getQueryData<SavedJobList>(queryKey)
      client.setQueryData<SavedJobList>(queryKey, (current) => {
        const rest = (current?.items ?? []).filter((item) => item.job_id !== jobId)
        const added = { job_id: jobId, saved_at: new Date().toISOString(), status: 'saved' as const, applied_on: null, note: null, job }
        return { items: save ? [added, ...rest] : rest }
      })
      return { previous }
    },
    onError: (_error, _input, context) => client.setQueryData(queryKey, context?.previous),
    onSettled: () => void client.invalidateQueries({ queryKey }),
  })
  return { setSaved: mutation.mutateAsync, isPending: mutation.isPending }
}

/** Changes the status, date applied or note of a saved job; the list shows it at once and is read again after. */
export function useUpdateApplication() {
  const { source, queryKey } = useSavedQuery()
  const client = useQueryClient()
  const mutation = useMutation({
    mutationFn: ({ jobId, changes }: { jobId: number; changes: SavedJobUpdate }) => source.updateSavedJob(jobId, changes),
    onMutate: async ({ jobId, changes }) => {
      await client.cancelQueries({ queryKey })
      const previous = client.getQueryData<SavedJobList>(queryKey)
      client.setQueryData<SavedJobList>(queryKey, (current) =>
        current ? { items: current.items.map((item) => (item.job_id === jobId ? { ...item, ...changes } : item)) } : current,
      )
      return { previous }
    },
    onError: (_error, _input, context) => client.setQueryData(queryKey, context?.previous),
    onSettled: () => void client.invalidateQueries({ queryKey }),
  })
  return { update: mutation.mutateAsync, isPending: mutation.isPending }
}

/** Removes every saved job. */
export function useClearSaved() {
  const { source, queryKey } = useSavedQuery()
  const client = useQueryClient()
  const { entries } = useSavedJobs()
  return async (): Promise<void> => {
    try {
      await Promise.all(entries.map((entry) => source.unsaveJob(entry.jobId)))
    } finally {
      await client.invalidateQueries({ queryKey })
    }
  }
}

export function useSaveProfile() {
  const { source, key } = useDataSource()
  const client = useQueryClient()
  const setActive = useSession((s) => s.setActiveProfileId)
  return useMutation({
    mutationFn: ({ id, profile }: { id: number | null; profile: ProfileWrite }) =>
      id == null ? source.createProfile(profile) : source.replaceProfile(id, profile),
    onSuccess: (saved) => {
      setActive(saved.id)
      restartPolling(client, key)
      void client.invalidateQueries({ queryKey: ['profiles', key] })
      void client.invalidateQueries({ queryKey: ['matches', key] })
    },
  })
}

/** How often to look at whether the automatic reading has stopped. */
const STOPPED_CHECK_MS = 15_000

/**
 * `stopped` is true for a profile that is still preparing after the automatic reading of the profiles gave up.
 * `refresh` looks again at once, for after something started the reading over.
 */
export function usePollingStopped(profile: Pick<Profile, 'matching_status'> | null | undefined): { stopped: boolean; refresh: () => void } {
  const client = useQueryClient()
  const ticked = useNow(STOPPED_CHECK_MS)
  const [refreshedAt, setRefreshedAt] = useState(0)
  const now = Math.max(ticked, refreshedAt)
  return { stopped: isPreparing(profile) && hasStoppedPolling(client, now), refresh: () => setRefreshedAt(Date.now()) }
}

/** Starts the automatic reading of the profiles again and reads them right now (the "Check again" action). */
export function useCheckAgain(): () => void {
  const { key } = useDataSource()
  const client = useQueryClient()
  return () => {
    restartPolling(client, key)
    void client.invalidateQueries({ queryKey: ['profiles', key] })
  }
}

/** Asks for the matching of a profile to be queued again (the Retry of a delayed profile) and reads the profiles from the start. */
export function useRetryMatching() {
  const { source, key } = useDataSource()
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => source.retryProfileMatching(id),
    onSuccess: () => {
      restartPolling(client, key)
      void client.invalidateQueries({ queryKey: ['profiles', key] })
    },
  })
}

export function useDeleteProfile() {
  const { source, key } = useDataSource()
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => source.deleteProfile(id),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['profiles', key] }),
  })
}
