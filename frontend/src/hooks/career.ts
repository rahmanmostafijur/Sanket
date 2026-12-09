import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { Career, CareerListInputs, CareerListKey, CareerPersonal, DeadlineReminders, Me } from '@/api/types'
import { useIsGuest } from '@/lib/auth'
import { useDataSource } from './data'

/** The career profile (`GET /career`). A 404 means the credential is not an account. */
export function useCareer() {
  const { source, key } = useDataSource()
  const guest = useIsGuest()
  return useQuery({
    queryKey: ['career', key],
    queryFn: ({ signal }) => source.getCareer(signal),
    enabled: !guest,
  })
}

/** Saves the personal part and updates the shared `me` data, so the sidebar shows the new name at once. */
export function useSaveCareerPersonal() {
  const { source, key } = useDataSource()
  const client = useQueryClient()
  return useMutation({
    mutationFn: (personal: CareerPersonal) => source.saveCareerPersonal(personal),
    onSuccess: (saved) => {
      client.setQueryData<Career>(['career', key], (career) => (career ? { ...career, personal: saved } : career))
      client.setQueryData<Me>(['me', key], (me) => (me ? { ...me, full_name: saved.full_name, headline: saved.headline } : me))
      void client.invalidateQueries({ queryKey: ['career', key] })
      void client.invalidateQueries({ queryKey: ['me', key] })
    },
  })
}

/** Replaces a whole list section. The completeness figure and years of experience are refetched. */
export function useSaveCareerList<K extends CareerListKey>(section: K) {
  const { source, key } = useDataSource()
  const client = useQueryClient()
  return useMutation({
    mutationFn: (items: CareerListInputs[K][]) => source.replaceCareerList(section, items),
    onSuccess: (saved) => {
      client.setQueryData<Career>(['career', key], (career) => (career ? { ...career, [section]: saved } : career))
      void client.invalidateQueries({ queryKey: ['career', key] })
    },
  })
}

/** Asks for a matching profile suggested by the career profile. Nothing is created. */
export function useMatchingDraft() {
  const { source } = useDataSource()
  return useMutation({ mutationFn: () => source.createMatchingDraft() })
}

/** The deadline reminder setting. `error` is a 404 for a credential that is not an account. */
export function useReminders() {
  const { source, key } = useDataSource()
  const guest = useIsGuest()
  return useQuery({
    queryKey: ['reminders', key],
    queryFn: ({ signal }) => source.getReminders(signal),
    enabled: !guest,
    retry: false,
  })
}

/** Stores the reminder setting; the screen shows the new value at once and goes back if it was refused. */
export function useSaveReminders() {
  const { source, key } = useDataSource()
  const client = useQueryClient()
  return useMutation({
    mutationFn: (reminders: DeadlineReminders) => source.saveReminders(reminders),
    onMutate: async (reminders) => {
      await client.cancelQueries({ queryKey: ['reminders', key] })
      const previous = client.getQueryData<DeadlineReminders>(['reminders', key])
      client.setQueryData(['reminders', key], reminders)
      return { previous }
    },
    onError: (_error, _input, context) => client.setQueryData(['reminders', key], context?.previous),
    onSettled: () => void client.invalidateQueries({ queryKey: ['reminders', key] }),
  })
}

/** The skills saved jobs and top matches ask for that the career profile lacks. */
export function useSkillGap() {
  const { source, key } = useDataSource()
  const guest = useIsGuest()
  return useQuery({
    queryKey: ['skill-gap', key],
    queryFn: ({ signal }) => source.getSkillGap(signal),
    enabled: !guest,
    retry: false,
  })
}
