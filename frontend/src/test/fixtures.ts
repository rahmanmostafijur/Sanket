import type { Job, Match, Profile } from '@/api/types'

export const JOB: Job = {
  job_id: 1,
  title: 'Backend Engineer',
  company: 'Acme',
  location: 'Berlin',
  source: 'example',
  source_name: 'Example Jobs',
  url: null,
  attribution: null,
  sources: [],
  published_at: null,
  first_seen_at: '2026-11-20T10:00:00Z',
  salary_text: null,
  extracted: null,
}

/** A stored match with no required-skill coverage; override what a test cares about. */
export function makeMatch(overrides: Partial<Match> = {}): Match {
  const id = overrides.id ?? 1
  return {
    id,
    job_id: overrides.job_id ?? id,
    score: 0.7,
    status: 'active',
    required_matched: 0,
    required_total: 0,
    required_missing: [],
    components: {},
    created_at: '2026-11-20T10:00:00Z',
    updated_at: '2026-11-20T10:00:00Z',
    job: { ...JOB, job_id: overrides.job_id ?? id },
    ...overrides,
  }
}

/** A saved profile that is fully matched; override what a test cares about. */
export function makeProfile(overrides: Partial<Profile> = {}): Profile {
  return {
    id: 1,
    name: 'Python backend',
    active: true,
    desired_titles: ['Backend Engineer'],
    required_skills: ['Python'],
    preferred_skills: [],
    seniorities: [],
    work_modes: [],
    employment_types: [],
    countries: [],
    locations: [],
    summary: 'Backend roles in fintech',
    min_score_override: null,
    strict_required_skills: false,
    embedding_status: 'ready',
    embedding_note: null,
    matching_status: 'ready',
    created_at: '2026-11-20T10:00:00Z',
    updated_at: '2026-11-21T10:00:00Z',
    ...overrides,
  }
}
