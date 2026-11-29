const TOKEN_PARAM = 'token'
const TOKEN_MAX_LENGTH = 1024

/** The reset token from a `#token=...` fragment, or null when there is none or it cannot be one. */
export function tokenFromHash(hash: string): string | null {
  const value = new URLSearchParams(hash.replace(/^#/, '')).get(TOKEN_PARAM)?.trim() ?? ''
  return value && value.length <= TOKEN_MAX_LENGTH ? value : null
}

/** Removes the fragment and query from the address bar, keeping the path and the router's history state. */
export function scrubAddressBar(): void {
  window.history.replaceState(window.history.state, '', window.location.pathname)
}
