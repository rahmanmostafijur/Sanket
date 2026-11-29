import { apiRequest, type ApiConfig } from './client'

/** Everything the account holds, as the JSON document the API builds. A 401 is handled like any other protected call. */
export function exportAccountData(config: ApiConfig, signal?: AbortSignal): Promise<unknown> {
  return apiRequest(config, '/account/export', { signal })
}

/** Erases the account and all its data after checking the password. A 400 means the password is wrong. */
export function deleteAccount(config: ApiConfig, password: string): Promise<void> {
  return apiRequest(config, '/account', { method: 'DELETE', body: { password } })
}
