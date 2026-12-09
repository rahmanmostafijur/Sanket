import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { cn } from '@/lib/cn'

/** The centred reading column the public pages share. */
export function ReadingPage({ title, intro, children }: { title: string; intro?: string; children: ReactNode }) {
  return (
    <article className="mx-auto w-full max-w-[720px] pb-6">
      <header className="mb-8">
        <h1 className="text-[28px] font-semibold tracking-[-0.02em] text-fg sm:text-[32px]">{title}</h1>
        {intro ? <p className="mt-3 text-[15.5px] leading-relaxed text-muted">{intro}</p> : null}
      </header>
      <div className="space-y-9">{children}</div>
    </article>
  )
}

export function PageSection({ title, children, className }: { title: string; children: ReactNode; className?: string }) {
  return (
    <section className={cn('space-y-3', className)}>
      <h2 className="text-[19px] font-semibold tracking-[-0.01em] text-fg">{title}</h2>
      <div className="space-y-3 text-[14.5px] leading-relaxed text-fg-2">{children}</div>
    </section>
  )
}

/** A link to another site: a new tab, and no opener. No `nofollow`, because some sources ask for a followed link. */
export function ExternalLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="tap-target font-medium text-accent underline-offset-2 hover:underline">
      {children}
    </a>
  )
}

export function PageLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link to={to} className="tap-target font-medium text-accent underline-offset-2 hover:underline">
      {children}
    </Link>
  )
}

/** A gap the owner still has to fill in. The text is one string so it reads, and can be found, as written. */
export function Todo({ children }: { children: string }) {
  return <span className="rounded bg-amber/10 px-1 text-amber">{`[TODO owner: ${children}]`}</span>
}

export const DRAFT_NOTE = 'This is a draft. The parts marked [TODO owner] still have to be completed.'

/** Shown at the top of a legal page for as long as it has gaps. */
export function DraftNote() {
  return (
    <p role="note" className="rounded-[10px] border border-amber/40 bg-amber/10 px-3.5 py-2.5 text-[13.5px] leading-relaxed text-amber">
      {DRAFT_NOTE}
    </p>
  )
}
