import { useMutation } from '@tanstack/react-query'
import type { AskMessage } from '@/api/types'
import { useDataSource } from './data'

/** Sends one question with the earlier messages. Nothing is kept on the server or in a cache. */
export function useAsk() {
  const { source } = useDataSource()
  return useMutation({
    mutationFn: ({ message, history }: { message: string; history: AskMessage[] }) => source.ask(message, history),
  })
}
