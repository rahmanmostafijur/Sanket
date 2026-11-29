import type { QueryClient } from '@tanstack/react-query'
import { forgetSession } from '@/lib/auth'
import { ONBOARDING_KEY } from '@/lib/onboarding'
import { safeStorage } from '@/lib/storage'
import { useJobRegistry } from '@/stores/jobRegistry'
import { useLiveFeed } from '@/stores/liveFeed'
import { usePreferences } from '@/stores/preferences'

/** Stored by an earlier version; "Reset this browser" removes it too. */
const LEGACY_SAVED_KEY = 'sanket.saved'

/**
 * Everything this browser holds about a deleted account: the credential, cached API data, the chosen
 * profile, the live feed, the jobs seen, recent searches and the getting-started flag. Display
 * preferences (view, sidebar, motion) are not about the account and stay.
 */
export function forgetAccountData(queryClient: QueryClient): void {
  forgetSession(queryClient)
  useLiveFeed.getState().reset()
  useJobRegistry.setState({ jobs: {} })
  usePreferences.getState().clearRecentSearches()
  const local = safeStorage('local')
  local.removeItem(LEGACY_SAVED_KEY)
  local.removeItem(ONBOARDING_KEY)
}
