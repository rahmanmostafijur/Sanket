import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'

interface PageHeaderProps {
  title: ReactNode
  /** Sits beside the heading, outside it, so the heading holds only the page title. */
  titleAside?: ReactNode
  description?: ReactNode
  actions?: ReactNode
  eyebrow?: ReactNode
  className?: string
}

export function PageHeader({ title, titleAside, description, actions, eyebrow, className }: PageHeaderProps) {
  const heading = <h1 className="text-display font-semibold tracking-[-0.03em] text-fg sm:text-display-lg">{title}</h1>
  return (
    <header className={cn('flex flex-wrap items-end justify-between gap-4 pb-6 pt-2', className)}>
      <div className="min-w-0">
        {eyebrow ? <div className="mb-2">{eyebrow}</div> : null}
        {titleAside ? (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            {heading}
            {titleAside}
          </div>
        ) : (
          heading
        )}
        {description ? <p className="mt-1.5 max-w-2xl text-lead text-muted">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2.5">{actions}</div> : null}
    </header>
  )
}
