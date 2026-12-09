import { ArrowLeft, Banknote, Building, CalendarClock, ExternalLink, FileText, Gauge, Globe, Layers, MapPin, Radar, SearchX, UserRound } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import type { Job, JobDetail, JobPosting, Match } from '@/api/types'
import { CompanyAvatar } from '@/components/jobs/CompanyAvatar'
import { GuestPrompt } from '@/components/auth/GuestPrompt'
import { SaveButton } from '@/components/jobs/JobCard'
import { MatchBreakdown, MatchReasons } from '@/components/match/MatchBreakdown'
import { MatchRing } from '@/components/match/MatchVisuals'
import { Button } from '@/components/ui/Button'
import { Card, Chip, Skeleton } from '@/components/ui/primitives'
import { EmptyState, ErrorState } from '@/components/ui/States'
import { Separator } from '@/components/ui/separator'
import { UnderlineTabs } from '@/components/ui/Tabs'
import { isNotFound, useActiveProfile, useJobDetail, useMatchIndex, useMatches } from '@/hooks/data'
import { useIsGuest } from '@/lib/auth'
import { descriptionBlocks } from '@/lib/description'
import { deadlineValue, employmentLabel, externalUrl, formatSalary, jobDate, jobLocation, percent, relativeTime, seniorityLabel, workModeLabel } from '@/lib/format'
import { sourceMeta } from '@/lib/sources'
import { useRegisteredJob } from '@/stores/jobRegistry'

type Tab = 'details' | 'why' | 'source'

interface JobView {
  job: Job | null
  /** The full record from `GET /jobs/{id}`, once loaded. */
  detail: JobDetail | null
  match: Match | null
  isLoading: boolean
  detailLoading: boolean
  /** The API says the job does not exist or is no longer listed. */
  notFound: boolean
  error: unknown
  retry: () => void
}

/** The job from `GET /jobs/{id}`; jobs this tab has already seen stand in while it loads. */
function useJob(jobId: number): JobView {
  const { profile, isLoading: profileLoading } = useActiveProfile()
  const matchesQuery = useMatches(profile?.id)
  const index = useMatchIndex(profile?.id)
  const detailQuery = useJobDetail(jobId)
  const fromRegistry = useRegisteredJob(jobId)
  const match = index.get(jobId) ?? null
  const notFound = isNotFound(detailQuery.error)
  const detail = detailQuery.data ?? null
  const fallback = notFound ? null : (match?.job ?? fromRegistry)
  return {
    job: detail ?? fallback,
    detail,
    match,
    isLoading: profileLoading || matchesQuery.isLoading || detailQuery.isLoading,
    detailLoading: detailQuery.isLoading,
    notFound,
    error: notFound ? null : detailQuery.error,
    retry: () => void detailQuery.refetch(),
  }
}

function Fact({ icon, label, value }: { icon: ReactNode; label: string; value: ReactNode }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-line bg-bg/40 p-3.5">
      <span className="mt-0.5 text-muted [&_svg]:size-4">{icon}</span>
      <div className="min-w-0">
        <dt className="text-caption text-subtle">{label}</dt>
        <dd className="mt-0.5 truncate text-body font-medium text-fg">{value}</dd>
      </div>
    </div>
  )
}

function Description({ text }: { text: string }) {
  return (
    <div className="mt-2 space-y-3 break-words text-body leading-relaxed text-fg-2">
      {descriptionBlocks(text).map((block, index) => {
        switch (block.kind) {
          case 'ul':
            return (
              <ul key={index} className="list-disc space-y-1 pl-5 marker:text-subtle">
                {block.items.map((item, itemIndex) => <li key={itemIndex}>{item}</li>)}
              </ul>
            )
          case 'ol':
            return (
              <ol key={index} className="list-decimal space-y-1 pl-5 marker:text-subtle">
                {block.items.map((item, itemIndex) => <li key={itemIndex}>{item}</li>)}
              </ol>
            )
          case 'h':
            return <h3 key={index} className="pt-4 text-lead font-semibold tracking-[-0.01em] text-fg first:pt-0">{block.text}</h3>
          default:
            return <p key={index} className="whitespace-pre-line">{block.text}</p>
        }
      })}
    </div>
  )
}

function DetailsTab({ job, detail, detailLoading }: { job: Job; detail: JobDetail | null; detailLoading: boolean }) {
  const url = externalUrl(job)
  const ex = job.extracted
  const source = job.source_name ?? job.source ?? 'the source'
  const years = ex?.min_years_experience
  const description = detail?.description?.trim()
  const facts = [
    { icon: <Globe />, label: 'Work mode', value: workModeLabel(ex?.work_mode) },
    { icon: <Gauge />, label: 'Seniority', value: seniorityLabel(ex?.seniority) },
    { icon: <Layers />, label: 'Employment type', value: employmentLabel(ex?.employment_type) },
    { icon: <MapPin />, label: 'Location', value: jobLocation(job) },
    { icon: <UserRound />, label: 'Experience', value: years != null ? `${years}+ years` : null },
    { icon: <Banknote />, label: 'Salary', value: formatSalary(job) },
    { icon: <CalendarClock />, label: 'Posted', value: relativeTime(jobDate(job)) },
    { icon: <CalendarClock />, label: 'Deadline', value: deadlineValue(job.deadline) ?? 'No deadline listed' },
    { icon: <Radar />, label: 'First seen by Sanket', value: relativeTime(job.first_seen_at) },
  ]
  const known = facts.filter((fact) => fact.value)
  const notStated = facts.filter((fact) => !fact.value).map((fact) => fact.label)
  return (
    <div className="space-y-7">
      <section>
        <h2 className="text-subhead font-semibold text-fg">About the role</h2>
        {detailLoading ? (
          <div className="mt-3 space-y-2"><Skeleton className="h-4 w-full rounded" /><Skeleton className="h-4 w-5/6 rounded" /><Skeleton className="h-4 w-2/3 rounded" /></div>
        ) : description ? (
          <>
            <Description text={description} />
            <p className="mt-3 text-caption text-subtle">
              Description from the listing on {source}{job.attribution ? `. ${job.attribution}` : ''}. Responsibilities and how to apply are on the original listing.
            </p>
          </>
        ) : (
          <p className="mt-2 text-body leading-relaxed text-fg-2">
            Sanket has no description for this posting, only the details it could read from it. The full description, responsibilities and how to apply are on the original listing at {source}.
          </p>
        )}
        {url ? (
          <a href={url} target="_blank" rel="noopener noreferrer" className="tap-target mt-3 inline-flex items-center gap-1.5 text-body font-medium text-accent hover:underline">
            <FileText className="size-4" /> Read the full description on {source} <ExternalLink className="size-3.5" />
          </a>
        ) : null}
      </section>
      <Separator className="bg-line" />
      <section>
        <h2 className="text-subhead font-semibold text-fg">Key details</h2>
        {known.length ? (
          <dl className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {known.map((fact) => <Fact key={fact.label} icon={fact.icon} label={fact.label} value={fact.value} />)}
          </dl>
        ) : null}
        {notStated.length ? <p className="mt-3 text-label text-subtle">Not stated: {notStated.join(', ')}</p> : null}
      </section>
      <Separator className="bg-line" />
      <section>
        <h2 className="text-subhead font-semibold text-fg">Key requirements</h2>
        {ex?.skills.length ? (
          <div className="mt-3 flex flex-wrap gap-2">{ex.skills.map((skill) => <Chip key={skill} className="h-7 px-3 text-label">{skill}</Chip>)}</div>
        ) : (
          <p className="mt-2 text-label text-muted">No skills are listed for this posting.</p>
        )}
        {ex === null ? <p className="mt-3 text-label text-subtle">Sanket has not read the details of this posting yet, so some information is missing.</p> : null}
      </section>
    </div>
  )
}

function PostingRow({ posting }: { posting: JobPosting }) {
  const url = externalUrl(posting)
  return (
    <li className="rounded-xl border border-line px-4 py-3 text-body text-fg-2">
      <div className="flex items-center gap-3">
        <span className="size-2.5 shrink-0 rounded-full" style={{ background: sourceMeta(posting.source)?.color }} />
        <span className="min-w-0 truncate font-medium text-fg">{posting.name}</span>
        {posting.published_at ? <span className="shrink-0 text-caption text-muted">{relativeTime(posting.published_at)}</span> : null}
        {url ? (
          <a href={url} target="_blank" rel="noopener noreferrer" className="tap-target ml-auto inline-flex shrink-0 items-center gap-1 text-label text-accent hover:underline">
            Original listing <ExternalLink className="size-3.5" />
          </a>
        ) : (
          <span className="ml-auto shrink-0 text-caption text-subtle">No link</span>
        )}
      </div>
      {posting.attribution ? <p className="mt-1.5 pl-[22px] text-label text-muted">{posting.attribution}</p> : null}
    </li>
  )
}

function SourceTab({ job, detail }: { job: Job; detail: JobDetail | null }) {
  const url = externalUrl(job)
  const sources = job.sources.length ? job.sources : job.source ? [{ source: job.source, name: job.source_name ?? job.source }] : []
  if (detail?.postings.length) {
    return (
      <div className="space-y-5">
        <div>
          <h2 className="text-lead font-semibold text-fg">Listed on</h2>
          <ul className="mt-3 space-y-2">
            {detail.postings.map((posting, index) => <PostingRow key={`${posting.source}-${index}`} posting={posting} />)}
          </ul>
        </div>
        <p className="flex items-center gap-2 text-label text-muted"><Building className="size-4" />{job.company}</p>
      </div>
    )
  }
  return (
    <div className="space-y-5">
      {job.attribution ? <p className="text-body text-fg-2">{job.attribution}.</p> : null}
      <div>
        <h2 className="text-lead font-semibold text-fg">Listed on</h2>
        <ul className="mt-3 space-y-2">
          {sources.map((source) => (
            <li key={source.source} className="flex items-center gap-3 rounded-xl border border-line px-4 py-3 text-body text-fg-2">
              <span className="size-2.5 rounded-full" style={{ background: sourceMeta(source.source)?.color }} />
              {source.name}
              {source.source === job.source && url ? (
                <a href={url} target="_blank" rel="noopener noreferrer" className="tap-target ml-auto inline-flex items-center gap-1 text-label text-accent hover:underline">
                  Original listing <ExternalLink className="size-3.5" />
                </a>
              ) : null}
            </li>
          ))}
        </ul>
      </div>
      <p className="flex items-center gap-2 text-label text-muted"><Building className="size-4" />{job.company}</p>
    </div>
  )
}

function NotMatched() {
  return (
    <Card className="p-6">
      <h2 className="text-subhead font-semibold text-fg">Your Match Breakdown</h2>
      <p className="mt-3 text-body leading-relaxed text-muted">
        This job is not among your profile’s matches, so there is no score to show. Jobs are scored when they pass your profile’s filters and threshold.
      </p>
      <Link to="/profile/matching" className="tap-target mt-4 inline-flex text-label font-medium text-accent hover:underline">Review your profile →</Link>
    </Card>
  )
}

export default function JobDetailPage() {
  const params = useParams()
  const navigate = useNavigate()
  const jobId = Number(params.jobId)
  const { job, detail, match, isLoading, detailLoading, notFound, error, retry } = useJob(jobId)
  const guest = useIsGuest()
  const [tab, setTab] = useState<Tab>('details')

  if (notFound && !job) {
    return (
      <EmptyState
        className="py-24"
        icon={<SearchX />}
        title="Job not found"
        description="This job does not exist or is no longer listed by any source."
        action={<><Button onClick={() => navigate('/discover')}>Discover jobs</Button><Button variant="primary" onClick={() => navigate('/')}>Your matches</Button></>}
      />
    )
  }
  if (!job && error) return <ErrorState error={error} onRetry={retry} className="py-24" />
  if (!job) {
    if (isLoading) return <div className="mx-auto max-w-[1180px] space-y-4 pt-4"><Skeleton className="h-40 rounded-[14px]" /><Skeleton className="h-80 rounded-[14px]" /></div>
    return (
      <EmptyState
        className="py-24"
        icon={<SearchX />}
        title="Job not available"
        description="This job could not be loaded. Open it from your search results, matches or saved jobs."
        action={<><Button onClick={() => navigate('/discover')}>Discover jobs</Button><Button variant="primary" onClick={() => navigate('/')}>Your matches</Button></>}
      />
    )
  }

  const url = externalUrl(job)
  const salary = formatSalary(job)
  const tags = [workModeLabel(job.extracted?.work_mode), employmentLabel(job.extracted?.employment_type), seniorityLabel(job.extracted?.seniority)].filter(Boolean) as string[]

  return (
    <div className="mx-auto max-w-[1180px] pt-2">
      <button type="button" onClick={() => (window.history.length > 1 ? navigate(-1) : navigate('/discover'))} className="mb-2 inline-flex min-h-10 items-center gap-2 text-body text-muted transition-colors hover:text-fg sm:mb-5 sm:min-h-0">
        <ArrowLeft className="size-4" /> Back to results
      </button>

      <Card className="p-5 sm:p-7">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start">
          <div className="flex min-w-0 flex-1 items-start gap-4 sm:gap-5">
            <CompanyAvatar company={job.company} size="lg" />
            <div className="min-w-0 flex-1">
              <h1 className="text-title font-semibold leading-tight tracking-[-0.02em] text-fg sm:text-display">{job.title}</h1>
              <p className="mt-1.5 text-lead text-fg-2">
                {job.company} <span className="text-subtle">•</span> <span className="text-info">{job.source_name ?? job.source}</span> <span className="text-subtle">•</span> {relativeTime(jobDate(job))}
              </p>
              <div className="mt-4 flex flex-wrap items-center gap-2">
                {tags.map((tag) => <Chip key={tag} className="h-7 px-3 text-label">{tag}</Chip>)}
                {salary ? <Chip className="h-7 gap-1.5 px-3 text-label"><Banknote className="size-3.5 text-amber" />{salary}</Chip> : null}
              </div>
            </div>
          </div>
          {/* On a phone the score and Save share a row and "View original" takes the full width below; from sm up the score sits above the two actions. */}
          <div className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-3 sm:grid-cols-[auto_auto] sm:justify-items-end sm:gap-y-4">
            {match ? (
              <div className="flex items-center gap-3 sm:col-span-2">
                <MatchRing score={match.score} size={60} stroke={5} />
                <div className="leading-tight"><p className="text-title font-semibold text-fg tabular">{percent(match.score)}%</p><p className="text-label text-muted">Match</p></div>
              </div>
            ) : null}
            <SaveButton job={job} className="col-start-2 size-10 border border-line-strong sm:col-start-1 sm:row-start-2 sm:size-10" />
            {url ? (
              <a href={url} target="_blank" rel="noopener noreferrer" className="col-span-2 row-start-2 inline-flex h-11 w-full items-center justify-center gap-2 whitespace-nowrap rounded-[10px] bg-accent px-4 text-body/[1.4286] font-semibold text-accent-ink hover:bg-accent-strong sm:col-span-1 sm:col-start-2 sm:h-10 sm:w-auto">
                View original <ExternalLink className="size-4" />
              </a>
            ) : (
              <span className="col-span-2 row-start-2 text-caption text-subtle sm:col-span-1 sm:col-start-2">No original link</span>
            )}
          </div>
        </div>
      </Card>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_400px]">
        <Card className="p-5 sm:p-7">
          <UnderlineTabs
            id="job-tabs"
            value={tab}
            onChange={setTab}
            className="mb-6 border-b border-line"
            items={[
              { value: 'details', label: 'Job Details' },
              { value: 'why', label: 'Why this job matches you' },
              { value: 'source', label: 'Source' },
            ]}
          />
          {tab === 'details' ? <DetailsTab job={job} detail={detail} detailLoading={detailLoading && !detail} /> : null}
          {tab === 'why' ? (
            match ? (
              <MatchReasons match={match} />
            ) : guest ? (
              <p className="text-body text-muted">Sign in and create a matching profile to see how this job fits you.</p>
            ) : (
              <p className="text-body text-muted">This job did not match your profile, so there is nothing to explain.</p>
            )
          ) : null}
          {tab === 'source' ? <SourceTab job={job} detail={detail} /> : null}
        </Card>
        <div className="space-y-6 lg:sticky lg:top-[100px] lg:self-start">
          {match ? <MatchBreakdown match={match} /> : guest ? <GuestPrompt description="Create a free account and a matching profile to see how this job fits you, and to save it." /> : <NotMatched />}
        </div>
      </div>
    </div>
  )
}
