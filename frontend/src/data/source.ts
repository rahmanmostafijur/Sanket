import type { ApiConfig } from '@/api/client'
import * as api from '@/api/endpoints'
import type {
  AskMessage,
  AskResponse,
  Career,
  CareerListInputs,
  CareerListKey,
  CareerPersonal,
  CvProposal,
  DeadlineReminders,
  JobDetail,
  JobListParams,
  JobListResponse,
  Match,
  MatchingDraft,
  Me,
  Profile,
  ProfileWrite,
  SavedJobItem,
  SavedJobList,
  SavedJobUpdate,
  SearchParams,
  JobFilterParams,
  SavedSearch,
  SavedSearchList,
  SavedSearchUpdate,
  SearchResponse,
  SkillGap,
} from '@/api/types'

/** Where the UI reads its data: the Sanket API. Pages only talk to this interface. */
export interface DataSource {
  health: (signal?: AbortSignal) => Promise<void>
  getMe: (signal?: AbortSignal) => Promise<Me>
  ask: (message: string, history: AskMessage[]) => Promise<AskResponse>
  listSavedSearches: (signal?: AbortSignal) => Promise<SavedSearchList>
  createSavedSearch: (name: string, q: string, filters: JobFilterParams) => Promise<SavedSearch>
  updateSavedSearch: (id: number, changes: SavedSearchUpdate) => Promise<SavedSearch>
  deleteSavedSearch: (id: number) => Promise<void>
  getReminders: (signal?: AbortSignal) => Promise<DeadlineReminders>
  saveReminders: (reminders: DeadlineReminders) => Promise<DeadlineReminders>
  getSkillGap: (signal?: AbortSignal) => Promise<SkillGap>
  getCareer: (signal?: AbortSignal) => Promise<Career>
  saveCareerPersonal: (personal: CareerPersonal) => Promise<CareerPersonal>
  replaceCareerList: <K extends CareerListKey>(section: K, items: CareerListInputs[K][]) => Promise<(CareerListInputs[K] & { id: number })[]>
  createMatchingDraft: () => Promise<MatchingDraft>
  importCv: (file: File) => Promise<CvProposal>
  search: (params: SearchParams, signal?: AbortSignal) => Promise<SearchResponse>
  /** Listed jobs without a query. */
  listJobs: (params: JobListParams, signal?: AbortSignal) => Promise<JobListResponse>
  /** One job with its description and every listing; rejects with a 404 ApiError when unknown. */
  getJob: (jobId: number, signal?: AbortSignal) => Promise<JobDetail>
  listSavedJobs: (signal?: AbortSignal) => Promise<SavedJobList>
  saveJob: (jobId: number) => Promise<SavedJobItem>
  /** Changes the status, date applied or note of a saved job. */
  updateSavedJob: (jobId: number, changes: SavedJobUpdate) => Promise<SavedJobItem>
  unsaveJob: (jobId: number) => Promise<void>
  listProfiles: (signal?: AbortSignal) => Promise<Profile[]>
  createProfile: (profile: ProfileWrite) => Promise<Profile>
  replaceProfile: (id: number, profile: ProfileWrite) => Promise<Profile>
  deleteProfile: (id: number) => Promise<void>
  retryProfileMatching: (id: number) => Promise<Profile>
  /** Every active match of a profile, oldest first (as the API pages them). */
  listAllMatches: (profileId: number, signal?: AbortSignal) => Promise<Match[]>
}

/** Pages of 100; a profile rarely has more than a few hundred active matches. */
const MATCH_PAGE = 100
const MAX_MATCH_PAGES = 10

export function apiSource(config: ApiConfig): DataSource {
  return {
    health: async (signal) => {
      await api.getHealth(config, signal)
    },
    getMe: (signal) => api.getMe(config, signal),
    ask: (message, history) => api.askSanket(config, message, history),
    listSavedSearches: (signal) => api.listSavedSearches(config, signal),
    createSavedSearch: (name, q, filters) => api.createSavedSearch(config, name, q, filters),
    updateSavedSearch: (id, changes) => api.updateSavedSearch(config, id, changes),
    deleteSavedSearch: (id) => api.deleteSavedSearch(config, id),
    getReminders: (signal) => api.getReminders(config, signal),
    saveReminders: (reminders) => api.saveReminders(config, reminders),
    getSkillGap: (signal) => api.getSkillGap(config, signal),
    getCareer: (signal) => api.getCareer(config, signal),
    saveCareerPersonal: (personal) => api.saveCareerPersonal(config, personal),
    replaceCareerList: (section, items) => api.replaceCareerList(config, section, items),
    createMatchingDraft: () => api.createMatchingDraft(config),
    importCv: (file) => api.importCv(config, file),
    search: (params, signal) => api.searchJobs(config, params, signal),
    listJobs: (params, signal) => api.listJobs(config, params, signal),
    getJob: (jobId, signal) => api.getJob(config, jobId, signal),
    listSavedJobs: (signal) => api.listSavedJobs(config, signal),
    saveJob: (jobId) => api.saveJob(config, jobId),
    updateSavedJob: (jobId, changes) => api.updateSavedJob(config, jobId, changes),
    unsaveJob: (jobId) => api.unsaveJob(config, jobId),
    listProfiles: (signal) => api.listProfiles(config, signal),
    createProfile: (profile) => api.createProfile(config, profile),
    replaceProfile: (id, profile) => api.replaceProfile(config, id, profile),
    deleteProfile: (id) => api.deleteProfile(config, id),
    retryProfileMatching: (id) => api.retryProfileMatching(config, id),
    listAllMatches: async (profileId, signal) => {
      const all: Match[] = []
      let afterId = 0
      for (let page = 0; page < MAX_MATCH_PAGES; page += 1) {
        const body = await api.listMatches(config, profileId, { afterId, limit: MATCH_PAGE, signal })
        all.push(...body.items)
        if (!body.has_more || body.next_after_id === null) break
        afterId = body.next_after_id
      }
      return all
    },
  }
}
