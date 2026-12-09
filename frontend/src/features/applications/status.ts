import type { ApplicationStatus } from '@/api/types'

/** In the order an application moves through them. */
export const APPLICATION_STATUSES: readonly ApplicationStatus[] = ['saved', 'applied', 'interviewing', 'offer', 'rejected']

export const STATUS_LABEL: Record<ApplicationStatus, string> = {
  saved: 'Saved',
  applied: 'Applied',
  interviewing: 'Interviewing',
  offer: 'Offer',
  rejected: 'Rejected',
}

/** What an empty group says, so the user knows how a job gets there. */
export const STATUS_EMPTY: Record<ApplicationStatus, string> = {
  saved: 'No saved jobs waiting. Jobs you bookmark stay here until you apply.',
  applied: 'No applications sent yet. Set a saved job to Applied once you have sent it.',
  interviewing: 'No interviews yet. Set a job to Interviewing when one is arranged.',
  offer: 'No offers yet. Set a job to Offer when you receive one.',
  rejected: 'No rejections recorded. Set a job to Rejected when the answer is no.',
}

/** The longest private note the API keeps. */
export const MAX_NOTE_LENGTH = 300
