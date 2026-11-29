import { CONTACT_PATH } from '@/components/layout/publicLinks'
import { JOB_SOURCES, REMOTIVE_SOURCE_ID, type JobSource } from './sources'
import { ExternalLink, PageLink, PageSection, ReadingPage, Todo } from './ReadingPage'

const STEPS = [
  {
    title: 'Collect',
    text: 'Sanket gathers job postings from public sources: job boards that share their listings openly and the career pages that companies publish.',
  },
  {
    title: 'Read',
    text: 'An automated reader goes through each posting and pulls out the details that matter: the skills it asks for, the level, whether the work is remote, hybrid or on site, and more.',
  },
  {
    title: 'Match',
    text: 'Jobs are matched to you. You describe what you are looking for in your profile, and the skills you require rank the jobs that fit first.',
  },
] as const

function HowItWorks() {
  return (
    <PageSection title="How it works">
      <ol className="grid gap-3 sm:grid-cols-3">
        {STEPS.map((step, index) => (
          <li key={step.title} className="rounded-[var(--radius-card)] border border-line bg-surface p-4">
            <p className="text-[12.5px] font-semibold text-accent">Step {index + 1}</p>
            <h3 className="mt-1 text-[15.5px] font-semibold text-fg">{step.title}</h3>
            <p className="mt-2 text-[13.5px] leading-relaxed text-muted">{step.text}</p>
          </li>
        ))}
      </ol>
      <p>Every job links to its original listing. Sanket never hides where a job came from, and you apply on the site that posted it.</p>
    </PageSection>
  )
}

function SourceItem({ source }: { source: JobSource }) {
  return (
    <li className="py-3">
      <ExternalLink href={source.url}>{source.name}</ExternalLink>
      <p className="mt-0.5 text-[13.5px] text-muted">{source.usage}</p>
    </li>
  )
}

function RemotiveCredit() {
  const remotive = JOB_SOURCES.find((source) => source.id === REMOTIVE_SOURCE_ID)
  if (!remotive?.creditPrefix) return null
  return (
    <p className="rounded-[10px] border border-accent/25 bg-accent/[0.05] px-4 py-3 text-[14.5px] text-fg">
      {remotive.creditPrefix} <ExternalLink href={remotive.url}>{remotive.name}</ExternalLink>. Each job links back to its original Remotive listing.
    </p>
  )
}

function DataSources() {
  return (
    <PageSection title="Data sources">
      <p>The job postings on Sanket come from these sources. The postings belong to the sources and the employers that wrote them.</p>
      <RemotiveCredit />
      <ul className="divide-y divide-line">
        {JOB_SOURCES.map((source) => (
          <SourceItem key={source.id} source={source} />
        ))}
      </ul>
    </PageSection>
  )
}

export default function AboutPage() {
  return (
    <ReadingPage title="About Sanket" intro="Sanket is a free job-matching tool. It collects remote and public job postings in one place and shows you the ones that fit your skills.">
      <HowItWorks />
      <PageSection title="Who built this">
        <p>
          <Todo>write a few sentences about who you are and why you built Sanket.</Todo>
        </p>
      </PageSection>
      <DataSources />
      <PageSection title="Questions">
        <p>
          Something wrong with a job, or a question about Sanket? Use the <PageLink to={CONTACT_PATH}>Contact page</PageLink>.
        </p>
      </PageSection>
    </ReadingPage>
  )
}
