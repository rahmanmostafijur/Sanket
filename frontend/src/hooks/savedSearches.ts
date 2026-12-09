import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { JobFilterParams, SavedSearchUpdate } from '@/api/types'
import { useIsGuest } from '@/lib/auth'
import { useDataSource } from './data'

/** The person's saved searches. A guest has none and no request is made. */
export function useSavedSearches() {
  const { source, key } = useDataSource()
  const guest = useIsGuest()
  return useQuery({
    queryKey: ['saved-searches', key],
    queryFn: ({ signal }) => source.listSavedSearches(signal),
    enabled: !guest,
  })
}

/** Create, rename, switch the alerts of, and delete saved searches; each reads the list again. */
export function useSavedSearchActions() {
  const { source, key } = useDataSource()
  const client = useQueryClient()
  const refresh = () => client.invalidateQueries({ queryKey: ['saved-searches', key] })
  const create = useMutation({
    mutationFn: (input: { name: string; q: string; filters: JobFilterParams }) => source.createSavedSearch(input.name, input.q, input.filters),
    onSuccess: refresh,
  })
  const update = useMutation({
    mutationFn: (input: { id: number; changes: SavedSearchUpdate }) => source.updateSavedSearch(input.id, input.changes),
    onSuccess: refresh,
  })
  const remove = useMutation({ mutationFn: (id: number) => source.deleteSavedSearch(id), onSuccess: refresh })
  return { create, update, remove }
}
