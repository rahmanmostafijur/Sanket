import type { JobFilterParams, SavedSearch } from '@/api/types'
import { employmentLabel, seniorityLabel, workModeLabel } from '@/lib/format'
import { filtersToParams, type JobFilters } from './filters'

const MONTHS_PER_YEAR = 12

/** The filters of Discover from the API's filter parameters (the reverse of `filtersToApi`). */
export function filtersFromApi(params: JobFilterParams): JobFilters {
  const monthly = params.salary_min && params.salary_currency === 'USD' ? Math.round(params.salary_min / MONTHS_PER_YEAR) : null
  return {
    workModes: params.work_mode ?? [],
    seniorities: params.seniority ?? [],
    employmentTypes: params.employment_type ?? [],
    sources: params.source ?? [],
    minMonthlyUsd: monthly,
  }
}

/** The Discover address that shows a saved search. */
export function savedSearchPath(search: Pick<SavedSearch, 'q' | 'filters'>): string {
  const base = new URLSearchParams()
  if (search.q) base.set('q', search.q)
  const query = filtersToParams(filtersFromApi(search.filters), base).toString()
  return query ? '/discover?' + query : '/discover'
}

/** A short line saying what a search looks for, for the lists and the save dialog. */
export function describeSearch(q: string, filters: JobFilters): string {
  const parts = [
    q ? '“' + q + '”' : 'All jobs',
    ...filters.workModes.map((value) => workModeLabel(value) ?? value),
    ...filters.seniorities.map((value) => seniorityLabel(value) ?? value),
    ...filters.employmentTypes.map((value) => employmentLabel(value) ?? value),
    ...filters.sources,
    ...(filters.minMonthlyUsd ? ['at least $' + filters.minMonthlyUsd.toLocaleString() + ' a month'] : []),
  ]
  return parts.join(' · ')
}
