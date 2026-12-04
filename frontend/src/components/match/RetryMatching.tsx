import { RotateCw } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { Button } from '@/components/ui/Button'
import { useRetryMatching } from '@/hooks/data'

/** The Retry of a profile whose matching is delayed. A failed attempt (too many requests, no queue) is said next to the button. */
export function RetryMatching({ profileId }: { profileId: number }) {
  const retry = useRetryMatching()
  return (
    <span className="inline-flex flex-col items-start gap-1.5">
      <Button variant="outline" size="sm" disabled={retry.isPending} onClick={() => retry.mutate(profileId)}>
        <RotateCw className={retry.isPending ? 'animate-spin' : undefined} /> {retry.isPending ? 'Retrying…' : 'Retry'}
      </Button>
      {retry.isError ? (
        <span role="alert" className="text-[13px] text-danger">
          {errorMessage(retry.error)}
        </span>
      ) : null}
    </span>
  )
}
