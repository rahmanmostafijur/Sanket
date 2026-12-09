import { Bookmark, Compass } from 'lucide-react'
import { useMemo } from 'react'
import { useNavigate } from 'react-router'
import type { ApplicationStatus } from '@/api/types'
import { PageHeader } from '@/components/layout/PageHeader'
import { Button } from '@/components/ui/Button'
import { Skeleton } from '@/components/ui/primitives'
import { EmptyState, ErrorState } from '@/components/ui/States'
import { APPLICATION_STATUSES, STATUS_EMPTY, STATUS_LABEL } from '@/features/applications/status'
import { useSavedJobs, type SavedEntry } from '@/hooks/data'
import { ApplicationRow } from './ApplicationRow'

function groupByStatus(entries: readonly SavedEntry[]): Record<ApplicationStatus, SavedEntry[]> {
  const groups: Record<ApplicationStatus, SavedEntry[]> = { saved: [], applied: [], interviewing: [], offer: [], rejected: [] }
  for (const entry of entries) groups[entry.status].push(entry)
  return groups
}

function StatusGroup({ status, entries }: { status: ApplicationStatus; entries: readonly SavedEntry[] }) {
  const headingId = `applications-${status}`
  return (
    <section aria-labelledby={headingId} className="space-y-3">
      <h2 id={headingId} className="flex items-baseline gap-2.5 text-subtitle font-semibold tracking-[-0.01em] text-fg">
        {STATUS_LABEL[status]}
        <span className="text-label font-normal text-muted tabular">{entries.length}</span>
      </h2>
      {entries.length ? (
        <ul className="space-y-3">
          {entries.map((entry) => <li key={entry.jobId}><ApplicationRow entry={entry} /></li>)}
        </ul>
      ) : (
        <p className="rounded-[var(--radius-card)] border border-dashed border-line px-5 py-4 text-label text-muted">
          {STATUS_EMPTY[status]}
        </p>
      )}
    </section>
  )
}

export default function ApplicationsPage() {
  const navigate = useNavigate()
  const { entries, isLoading, error, refetch } = useSavedJobs()
  const groups = useMemo(() => groupByStatus(entries), [entries])

  return (
    <div className="mx-auto max-w-[900px]">
      <PageHeader title="My applications" description="Where each saved job stands. Only you can see this page." />
      {error ? (
        <ErrorState error={error} onRetry={refetch} className="rounded-[14px] border border-line bg-surface" />
      ) : isLoading ? (
        <div className="space-y-4">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-28 rounded-[14px]" />)}</div>
      ) : entries.length === 0 ? (
        <EmptyState
          className="rounded-[14px] border border-line bg-surface py-20"
          icon={<Bookmark />}
          title="No saved jobs to track yet"
          description="Save a job with its bookmark, then come back here to mark when you apply."
          action={<Button variant="primary" onClick={() => navigate('/discover')}><Compass /> Discover jobs</Button>}
        />
      ) : (
        <div className="space-y-8">
          {APPLICATION_STATUSES.map((status) => <StatusGroup key={status} status={status} entries={groups[status]} />)}
        </div>
      )}
    </div>
  )
}
