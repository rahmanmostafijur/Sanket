import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Logo } from '@/components/brand/Logo'
import { Footer } from '@/components/layout/Footer'
import { Toaster } from '@/components/ui/Toaster'
import { Card, CardContent, CardDescription, CardFooter, CardHeader } from '@/components/ui/card'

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
      <main className="grid flex-1 place-items-center px-4 py-10">
        <div className="w-full max-w-sm space-y-4">
          <Card className="w-full gap-6 [--card-spacing:--spacing(6)]">
            <CardHeader className="justify-items-center gap-4 text-center">
              <Link to="/" aria-label="Sanket home" rel="noreferrer">
                <Logo />
              </Link>
              <h1 data-slot="card-title" className="text-xl font-semibold leading-snug text-fg">{title}</h1>
              {description ? <CardDescription className="text-muted">{description}</CardDescription> : null}
            </CardHeader>
            <CardContent>{children}</CardContent>
            {footer ? <CardFooter className="justify-center border-t border-line text-[13.5px] text-muted">{footer}</CardFooter> : null}
          </Card>
          <p className="text-center text-[13px] text-subtle">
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
    <div role="alert" className="rounded-[10px] border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-[13px] leading-relaxed text-danger">
      {children}
    </div>
  )
}
