import { Link } from 'react-router'
import type { SkillGap } from '@/api/types'
import { Skeleton } from '@/components/ui/skeleton'
import { Card } from '@/components/ui/primitives'
import { useSkillGap } from '@/hooks/career'

function jobsWord(count: number): string {
  return count === 1 ? '1 job' : `${count} jobs`
}

function Source({ gap }: { gap: SkillGap }) {
  const listed = gap.jobs_with_skills < gap.jobs ? ` ${jobsWord(gap.jobs_with_skills)} of them list skills.` : ''
  return (
    <p className="mt-4 border-t border-line pt-3 text-caption text-muted">
      Counted from {jobsWord(gap.jobs)}: your saved jobs and your best matches.{listed}
    </p>
  )
}

function Body({ gap }: { gap: SkillGap }) {
  if (gap.profile_skills === 0) {
    return (
      <p className="mt-3 text-body text-muted">
        Add the skills you have to your profile and Sanket shows which ones your saved jobs and best matches ask for that you lack.{' '}
        <Link to="/profile/skills" className="font-medium text-accent hover:underline">Add skills</Link>
      </p>
    )
  }
  if (gap.jobs_with_skills === 0) {
    return (
      <p className="mt-3 text-body text-muted">
        Nothing to compare yet. Save jobs that list skills, or create a matching profile to get matches, and the skills you lack show up here.{' '}
        <Link to="/discover" className="font-medium text-accent hover:underline">Discover jobs</Link>
      </p>
    )
  }
  return (
    <>
      {gap.missing.length ? (
        <ol className="mt-3 divide-y divide-line">
          {gap.missing.map((item) => (
            <li key={item.skill} className="flex items-baseline justify-between gap-4 py-2.5 text-body">
              <span className="min-w-0 break-words font-medium text-fg">{item.skill}</span>
              <span className="shrink-0 text-label text-muted tabular">{item.jobs} of {jobsWord(gap.jobs_with_skills)}</span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="mt-3 text-body text-muted">Your profile has every skill these jobs list.</p>
      )}
      <Source gap={gap} />
    </>
  )
}

/** Skills that saved jobs and top matches ask for and the career profile lacks, most asked first. */
export function SkillGapCard() {
  const gap = useSkillGap()
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-subhead font-semibold text-fg">Skills to add</h2>
      <p className="mt-1 text-label text-muted">Skills your saved jobs and best matches ask for that your profile does not list, most asked first.</p>
      {gap.isLoading ? (
        <Skeleton className="mt-3 h-24 rounded-xl" />
      ) : gap.data ? (
        <Body gap={gap.data} />
      ) : (
        <p className="mt-3 text-body text-muted" role="alert">The skills could not be counted right now. Reload the page to try again.</p>
      )}
    </Card>
  )
}
