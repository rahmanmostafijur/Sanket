import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import type { Match, Profile } from '@/api/types'
import { TooltipProvider } from '@/components/ui/tooltip'
import { useSession } from '@/stores/session'

/** Answers the endpoints a matches page reads: the profiles, and the matches of profile 1. */
export function stubMatchesApi(profiles: Profile[], matches: Match[]): void {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input).replace(/^\/api/, '')
      const body = path.startsWith('/profiles/1/matches')
        ? { items: matches, next_after_id: null, has_more: false }
        : path.startsWith('/profiles')
          ? { items: profiles }
          : null
      return body ? new Response(JSON.stringify(body), { status: 200 }) : new Response(JSON.stringify({ error: { code: 'not_found', message: 'not found' } }), { status: 404 })
    }),
  )
}

export function signIn(): void {
  window.localStorage.clear()
  useSession.setState({ activeProfileId: null, token: 'header.payload.signature' })
}

export function renderWithApp(page: ReactElement): void {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <TooltipProvider>{page}</TooltipProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
