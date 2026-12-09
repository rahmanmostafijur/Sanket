import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Logo } from '@/components/brand/Logo'
import { Footer } from '@/components/layout/Footer'
import { SkipLink } from '@/components/layout/SkipLink'
import { Toaster } from '@/components/ui/Toaster'
import { Card } from '@/components/ui/primitives'
import { cn } from '@/lib/cn'

interface AuthCardProps {
  title: string
  description?: string
  children: ReactNode
  footer?: ReactNode
}

/** The centred card the sign-in and sign-up pages share. */
export function AuthCard({ title, description, children, footer }: AuthCardProps) {
  return (
    <div className="flex min-h-dvh flex-col bg-bg">
      <SkipLink />
      <main id="main" tabIndex={-1} className="grid flex-1 place-items-center px-4 py-10 focus:outline-none">
        <div className="w-full max-w-sm space-y-4">
          <Card className={cn('flex w-full flex-col gap-6 overflow-hidden pt-6', footer ? null : 'pb-6')}>
            <div className="grid justify-items-center gap-4 px-6 text-center">
              <Link to="/" aria-label="Sanket home" rel="noreferrer" className="flex min-h-10 items-center">
                <Logo />
              </Link>
              <h1 className="text-heading font-semibold leading-snug text-fg">{title}</h1>
              {description ? <p className="text-body text-muted">{description}</p> : null}
            </div>
            <div className="px-6">{children}</div>
            {footer ? <div className="flex items-center justify-center border-t border-line bg-elevated/50 p-6 text-label text-muted">{footer}</div> : null}
          </Card>
          <p className="text-center text-label text-subtle">
            <Link to="/" rel="noreferrer" className="tap-target hover:text-fg">Browse jobs without an account</Link>
          </p>
        </div>
      </main>
      <Footer />
      {/* These pages sit outside the app shell, which owns the toasts elsewhere (for example "Your account was deleted."). */}
      <Toaster />
    </div>
  )
}

/** A form-level problem, announced to screen readers. */
export function FormError({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="rounded-[10px] border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-label leading-relaxed text-danger">
      {children}
    </div>
  )
}
