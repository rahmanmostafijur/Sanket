import { UserRoundPlus } from 'lucide-react'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/Button'
import { cn } from '@/lib/cn'

/** A small nudge above a job list for a signed-in user who has no matching profile yet. It never blocks the list. */
export function MatchingProfileBanner({ className }: { className?: string }) {
  const navigate = useNavigate()
  return (
    <section
      aria-label="Matching profile"
      className={cn('flex flex-col gap-3 rounded-[12px] border border-accent/20 bg-accent/[0.04] px-4 py-3 sm:flex-row sm:items-center', className)}
    >
      <UserRoundPlus className="hidden size-5 shrink-0 text-accent sm:block" aria-hidden="true" />
      <p className="min-w-0 flex-1 text-[14px] text-fg-2">Create a matching profile to rank jobs for you</p>
      <Button variant="primary" size="sm" onClick={() => navigate('/profile/matching')}>Create matching profile</Button>
    </section>
  )
}
