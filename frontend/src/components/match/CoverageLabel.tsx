import { CircleCheck, CircleDashed } from 'lucide-react'
import type { Coverage } from '@/features/match/coverage'
import { describeCoverage } from '@/features/match/coverage'
import { cn } from '@/lib/cn'

const FULL_STYLE = 'border-accent/25 bg-accent/[0.07] text-accent'
const PARTIAL_STYLE = 'border-amber/25 bg-amber/[0.07] text-amber'

/**
 * How many of the profile's required skills a job has, and which it lacks.
 * Renders nothing when the profile has no required skills.
 */
export function CoverageLabel({ match, className }: { match: Coverage; className?: string }) {
  const view = describeCoverage(match)
  if (!view) return null
  const Icon = view.full ? CircleCheck : CircleDashed
  const missing = view.missing.length ? `Missing: ${view.missing.join(', ')}` : null
  return (
    <span data-testid="coverage-label" className={cn('flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1', className)}>
      <span className={cn('inline-flex h-6 shrink-0 items-center gap-1.5 rounded-full border px-2.5 text-caption font-medium', view.full ? FULL_STYLE : PARTIAL_STYLE)}>
        <Icon aria-hidden className="size-3.5" />
        {view.text}
      </span>
      {missing ? <span title={missing} className="min-w-0 truncate text-caption text-muted">{missing}</span> : null}
    </span>
  )
}
