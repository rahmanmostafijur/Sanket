import { apiRequest, buildUrl, type ApiConfig } from './client'
import type {
  AccessToken,
  AskMessage,
  AskResponse,
  Career,
  CareerListInputs,
  CareerListKey,
  CareerPersonal,
  Credentials,
  DeadlineReminders,
  CvProposal,
  JobDetail,
  JobListParams,
  JobListResponse,
  Me,
  MessageOut,
  MatchingDraft,
  MatchList,
  Profile,
  ProfileWrite,
  SavedJobItem,
  SavedJobList,
  SavedJobUpdate,
  SearchParams,
  SearchResponse,
  StreamToken,
  SkillGap,
  JobFilterParams,
  SavedSearch,
  SavedSearchList,
  SavedSearchUpdate,
} from './types'

/** Every call the frontend makes to the Sanket API. Paths match backend/src/sanket/api/routers. */

export function getHealth(config: ApiConfig, signal?: AbortSignal): Promise<unknown> {
  return apiRequest(config, '/healthz', { signal })
}

/** Creates an account and returns a token for it. A 401 here is not a lost session, so it is not reported. */
export function signUp(config: ApiConfig, credentials: Credentials): Promise<AccessToken> {
  return apiRequest(config, '/auth/signup', { method: 'POST', body: credentials, reportUnauthorized: false })
}

/** Signs in with an email and password. A wrong password is a 401 that must stay on the sign-in page. */
export function logIn(config: ApiConfig, credentials: Credentials): Promise<AccessToken> {
  return apiRequest(config, '/auth/login', { method: 'POST', body: credentials, reportUnauthorized: false })
}

/** Asks for a reset link. The answer is the same whether or not the email has an account. */
export function forgotPassword(config: ApiConfig, email: string): Promise<MessageOut> {
  return apiRequest(config, '/auth/forgot-password', { method: 'POST', body: { email }, reportUnauthorized: false })
}

/** Sets a new password with the token from a reset link. A 400 means the link is invalid, expired or used. */
export function resetPassword(config: ApiConfig, token: string, password: string): Promise<MessageOut> {
  return apiRequest(config, '/auth/reset-password', { method: 'POST', body: { token, password }, reportUnauthorized: false })
}

/** Changes the signed-in account's password and returns a new token that replaces the current one. */
export function changePassword(config: ApiConfig, currentPassword: string, newPassword: string): Promise<AccessToken> {
  return apiRequest(config, '/auth/change-password', {
    method: 'POST',
    body: { current_password: currentPassword, new_password: newPassword },
  })
}

/** The signed-in account; a 404 means the credential is not an account (API key). */
export function getMe(config: ApiConfig, signal?: AbortSignal): Promise<Me> {
  return apiRequest(config, '/me', { signal })
}

/** Asks Sanket a question; `history` holds the earlier messages of the conversation (at most 10). */
export function askSanket(config: ApiConfig, message: string, history: AskMessage[]): Promise<AskResponse> {
  return apiRequest(config, '/ask', { method: 'POST', body: { message, history } })
}

export function listSavedSearches(config: ApiConfig, signal?: AbortSignal): Promise<SavedSearchList> {
  return apiRequest(config, '/saved-searches', { signal })
}

/** Saves a search with its email alerts on; a 409 means the name is taken or 10 are saved already. */
export function createSavedSearch(config: ApiConfig, name: string, q: string, filters: JobFilterParams): Promise<SavedSearch> {
  return apiRequest(config, '/saved-searches', { method: 'POST', body: { name, q, filters } })
}

export function updateSavedSearch(config: ApiConfig, id: number, changes: SavedSearchUpdate): Promise<SavedSearch> {
  return apiRequest(config, `/saved-searches/${id}`, { method: 'PATCH', body: changes })
}

export function deleteSavedSearch(config: ApiConfig, id: number): Promise<void> {
  return apiRequest(config, `/saved-searches/${id}`, { method: 'DELETE' })
}

/** The account's deadline reminder setting; a 404 means the credential is not an account. */
export function getReminders(config: ApiConfig, signal?: AbortSignal): Promise<DeadlineReminders> {
  return apiRequest(config, '/me/reminders', { signal })
}

/** Replaces the deadline reminder setting. */
export function saveReminders(config: ApiConfig, reminders: DeadlineReminders): Promise<DeadlineReminders> {
  return apiRequest(config, '/me/reminders', { method: 'PUT', body: reminders })
}

/** The skills the saved jobs and top matches ask for that the career profile lacks. */
export function getSkillGap(config: ApiConfig, signal?: AbortSignal): Promise<SkillGap> {
  return apiRequest(config, '/career/skill-gap', { signal })
}

/** The whole career profile; a new account gets empty values, a credential that is not an account a 404. */
export function getCareer(config: ApiConfig, signal?: AbortSignal): Promise<Career> {
  return apiRequest(config, '/career', { signal })
}

/** Replaces every personal field. */
export function saveCareerPersonal(config: ApiConfig, personal: CareerPersonal): Promise<CareerPersonal> {
  return apiRequest(config, '/career/personal', { method: 'PUT', body: personal })
}

/** Replaces one whole list section in one step and returns it with ids. */
export async function replaceCareerList<K extends CareerListKey>(
  config: ApiConfig,
  section: K,
  items: CareerListInputs[K][],
): Promise<(CareerListInputs[K] & { id: number })[]> {
  const body = await apiRequest<{ items: (CareerListInputs[K] & { id: number })[] }>(config, `/career/${section}`, { method: 'PUT', body: { items } })
  return body.items
}

/** Suggests a matching profile from the career profile. Saves nothing. */
export function createMatchingDraft(config: ApiConfig): Promise<MatchingDraft> {
  return apiRequest(config, '/career/matching-draft', { method: 'POST' })
}

/** Reads a PDF or DOCX and returns what it says. The API saves nothing. */
export function importCv(config: ApiConfig, file: File): Promise<CvProposal> {
  return apiRequest(config, '/cv/import', { method: 'POST', rawBody: file })
}

export function searchJobs(
  config: ApiConfig,
  params: SearchParams,
  signal?: AbortSignal,
): Promise<SearchResponse> {
  const { q, ...rest } = params
  return apiRequest(config, '/search', { query: { q, ...rest }, signal })
}

/** Browse listed jobs without a query, newest first by default. */
export function listJobs(
  config: ApiConfig,
  params: JobListParams,
  signal?: AbortSignal,
): Promise<JobListResponse> {
  return apiRequest(config, '/jobs', { query: { ...params }, signal })
}

export function getJob(config: ApiConfig, jobId: number, signal?: AbortSignal): Promise<JobDetail> {
  return apiRequest(config, `/jobs/${jobId}`, { signal })
}

export function listSavedJobs(config: ApiConfig, signal?: AbortSignal): Promise<SavedJobList> {
  return apiRequest(config, '/saved-jobs', { signal })
}

/** Idempotent: saving a job that is already saved returns the existing entry. */
export function saveJob(config: ApiConfig, jobId: number): Promise<SavedJobItem> {
  return apiRequest(config, `/saved-jobs/${jobId}`, { method: 'PUT' })
}

/** Sets the status, date applied or note of a saved job. A job that is not saved is a 404. */
export function updateSavedJob(config: ApiConfig, jobId: number, changes: SavedJobUpdate): Promise<SavedJobItem> {
  return apiRequest(config, `/saved-jobs/${jobId}`, { method: 'PATCH', body: changes })
}

/** Idempotent: removing a job that is not saved succeeds. */
export function unsaveJob(config: ApiConfig, jobId: number): Promise<void> {
  return apiRequest(config, `/saved-jobs/${jobId}`, { method: 'DELETE' })
}

export async function listProfiles(config: ApiConfig, signal?: AbortSignal): Promise<Profile[]> {
  const body = await apiRequest<{ items: Profile[] }>(config, '/profiles', { signal })
  return body.items
}

export function createProfile(config: ApiConfig, profile: ProfileWrite): Promise<Profile> {
  return apiRequest(config, '/profiles', { method: 'POST', body: profile })
}

export function replaceProfile(config: ApiConfig, id: number, profile: ProfileWrite): Promise<Profile> {
  return apiRequest(config, `/profiles/${id}`, { method: 'PUT', body: profile })
}

export function deleteProfile(config: ApiConfig, id: number): Promise<void> {
  return apiRequest(config, `/profiles/${id}`, { method: 'DELETE' })
}

/** Queues the embedding and the matching of the owner's profile again; answers with the profile. */
export function retryProfileMatching(config: ApiConfig, id: number): Promise<Profile> {
  return apiRequest(config, `/profiles/${id}/retry-matching`, { method: 'POST' })
}

export function listMatches(
  config: ApiConfig,
  profileId: number,
  options: { afterId?: number; limit?: number; signal?: AbortSignal } = {},
): Promise<MatchList> {
  return apiRequest(config, `/profiles/${profileId}/matches`, {
    query: { after_id: options.afterId ?? 0, limit: options.limit ?? 100 },
    signal: options.signal,
  })
}

export function mintStreamToken(config: ApiConfig, profileId: number): Promise<StreamToken> {
  return apiRequest(config, '/auth/stream-token', { method: 'POST', body: { profile_id: profileId } })
}

export function feedPath(profileId: number): string {
  return `/profiles/${profileId}/matches/stream`
}

/** EventSource URL for a profile's feed, with an optional stream token and resume point. */
export function streamUrl(
  config: ApiConfig,
  profileId: number,
  options: { token?: StreamToken | null; lastEventId?: number | null } = {},
): string {
  const { token, lastEventId } = options
  return buildUrl(config.baseUrl, token?.path ?? feedPath(profileId), {
    ...(token ? { [token.query_parameter]: token.token } : {}),
    last_event_id: lastEventId ?? undefined,
  })
}
