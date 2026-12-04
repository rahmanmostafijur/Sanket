import { RefreshCw } from 'lucide-react'
import type { Profile } from '@/api/types'
import { Button } from '@/components/ui/Button'
import { STOPPED_NOTE } from '@/features/match/status'
import { useCheckAgain, usePollingStopped } from '@/hooks/data'

/**
 * For a profile that is still preparing after the page stopped reading the profiles by itself: says so and offers
 * "Check again", which reads them now and starts the automatic reading over. Nothing is shown while that still runs.
 */
export function CheckAgain({ profile, withNote = false }: { profile: Pick<Profile, 'matching_status'>; withNote?: boolean }) {
  const { stopped, refresh } = usePollingStopped(profile)
  const checkAgain = useCheckAgain()
  if (!stopped) return null
  return (
    <span className="inline-flex flex-wrap items-center gap-2.5">
      {withNote ? <span className="text-[13px] text-muted">{STOPPED_NOTE}</span> : null}
      <Button
        variant="outline"
        size="sm"
        onClick={() => {
          checkAgain()
          refresh()
        }}
      >
        <RefreshCw /> Check again
      </Button>
    </span>
  )
}
