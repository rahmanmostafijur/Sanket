import { Suspense } from 'react'
import { Link, Outlet, useLocation } from 'react-router'
import { Logo } from '@/components/brand/Logo'
import { returnState } from '@/hooks/useAuthNavigation'
import { SIGN_IN_PATH } from '@/lib/auth'
import { useSession } from '@/stores/session'
import { AppShell } from './AppShell'
import { Footer } from './Footer'
import { SkipLink } from './SkipLink'

function MinimalShell() {
  const location = useLocation()
  return (
    <div className="flex min-h-dvh flex-col bg-bg">
      <SkipLink />
      <header className="flex items-center justify-between gap-4 border-b border-line px-4 py-3 sm:px-6 lg:px-10">
        <Link to="/" aria-label="Sanket home" className="flex min-h-10 items-center sm:min-h-0">
          <Logo />
        </Link>
        <Link
          to={SIGN_IN_PATH}
          state={returnState(location)}
          className="inline-flex h-8 items-center rounded-lg bg-accent px-3 text-label font-semibold text-accent-ink transition-colors hover:bg-accent-strong"
        >
          Sign in
        </Link>
      </header>
      <main id="main" tabIndex={-1} className="min-w-0 flex-1 px-4 pb-12 pt-8 focus:outline-none sm:px-6">
        <Suspense fallback={null}>
          <Outlet />
        </Suspense>
      </main>
      <Footer />
    </div>
  )
}

/** Public pages: inside the app shell for a signed-in visitor, under a minimal header for everyone else. */
export function PublicLayout() {
  const signedIn = useSession((s) => s.token !== null)
  return signedIn ? <AppShell /> : <MinimalShell />
}
