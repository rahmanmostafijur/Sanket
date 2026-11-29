export interface JobSource {
  id: string
  name: string
  /** The source's public website. */
  url: string
  /** One line on how its data is used, following the attribution wording the source asks for. */
  usage: string
  /** The credit line a source asks to be shown next to its data, up to the linked name. */
  creditPrefix?: string
}

/**
 * Every source whose jobs Sanket shows, as listed in docs/sources.md. Each posting links back to its
 * original listing. Keep this list and that page in step.
 */
export const JOB_SOURCES: readonly JobSource[] = [
  {
    id: 'remoteok',
    name: 'Remote OK',
    url: 'https://remoteok.com',
    usage: 'Remote jobs, each with a link back to its Remote OK listing. Remote OK is named as the source of its jobs.',
  },
  {
    id: 'remotive',
    name: 'Remotive',
    url: 'https://remotive.com',
    usage: 'Remote jobs, each with a link back to its original Remotive listing.',
    creditPrefix: 'Remote jobs data provided by',
  },
  {
    id: 'weworkremotely',
    name: 'We Work Remotely',
    url: 'https://weworkremotely.com',
    usage: 'Remote jobs from its public feed, each with a link back to We Work Remotely.',
  },
  {
    id: 'jobicy',
    name: 'Jobicy',
    url: 'https://jobicy.com',
    usage: 'Remote jobs, each applied for through its Jobicy listing; a job is marked as unavailable once Jobicy closes it.',
  },
  {
    id: 'himalayas',
    name: 'Himalayas',
    url: 'https://himalayas.app',
    usage: 'Remote jobs, each applied for through its Himalayas link; a job is removed once it expires.',
  },
  {
    id: 'greenhouse',
    name: 'Greenhouse boards',
    url: 'https://www.greenhouse.com',
    usage: 'Public job boards that companies publish on Greenhouse. The postings belong to each employer and link back to the original posting.',
  },
  {
    id: 'lever',
    name: 'Lever boards',
    url: 'https://www.lever.co',
    usage: 'Public job boards that companies publish on Lever. The postings belong to each employer and link back to the original posting.',
  },
  {
    id: 'ashby',
    name: 'Ashby boards',
    url: 'https://www.ashbyhq.com',
    usage: 'Public job boards that companies publish on Ashby. The postings belong to each employer and link back to the original posting.',
  },
  {
    id: 'jobtech_se',
    name: 'JobTech Sweden (Arbetsförmedlingen)',
    url: 'https://arbetsformedlingen.se',
    usage: 'Open data from the Swedish Public Employment Service (Arbetsförmedlingen), free to use and share. Each job links back to its Platsbanken page.',
  },
  {
    id: 'usajobs',
    name: 'USAJOBS',
    url: 'https://www.usajobs.gov',
    usage: 'Public job announcements from the United States federal government, with USAJOBS named as the source. Sanket is not endorsed by the U.S. Office of Personnel Management.',
  },
]

export const REMOTIVE_SOURCE_ID = 'remotive'
