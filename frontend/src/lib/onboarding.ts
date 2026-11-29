import { safeStorage } from '@/lib/storage'

export const ONBOARDING_KEY = 'sanket.onboarding'
const SHOW = 'show'
const DISMISSED = 'dismissed'

const store = safeStorage('local')

/** Called when an account has just been created: the Overview page then shows the getting-started card. */
export function markFreshSignUp(): void {
  store.setItem(ONBOARDING_KEY, SHOW)
}

/** True after a fresh sign-up and until the card is dismissed. Never throws when storage is blocked. */
export function shouldShowOnboarding(): boolean {
  return store.getItem(ONBOARDING_KEY) === SHOW
}

/** Remembers, for this browser, that the card was dismissed. */
export function dismissOnboarding(): void {
  store.setItem(ONBOARDING_KEY, DISMISSED)
}
