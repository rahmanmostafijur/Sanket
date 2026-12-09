import { CircleX, Inbox, KeyRound, Unplug } from 'lucide-react'
import type { ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, errorMessage } from '@/api/client'
import { cn } from '@/lib/cn'
import { IS_DEV } from '@/lib/env'
import { Button } from './Button'

interface EmptyStateProps {
  icon?: ReactNode
  title: string
  /** The element for the title: a page-level state is the page's heading. */
  titleAs?: 'p' | 'h1'
  description?: ReactNode
  action?: ReactNode
  className?: string
}

export function EmptyState({ icon, title, titleAs: Title = 'p', description, action, className }: EmptyStateProps) {
  return (
    <div className={cn('flex flex-col items-center justify-center px-6 py-12 text-center', className)}>
      <div className="mb-4 grid size-12 place-items-center rounded-2xl border border-line-strong bg-elevated text-muted [&_svg]:size-5">
        {icon ?? <Inbox />}
      </div>
      <Title className="text-[15px] font-semibold text-fg">{title}</Title>
      {description ? <p className="mt-1.5 max-w-sm text-sm leading-relaxed text-muted">{description}</p> : null}
      {action ? <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div> : null}
    </div>
  )
}

/** Error panel that tells unreachable, unauthorised and other failures apart. */
export function ErrorState({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  const navigate = useNavigate()
  const apiError = error instanceof ApiError ? error : null
  if (apiError?.isUnauthorized) {
    return (
      <EmptyState
        className={className}
        icon={<KeyRound />}
        title="Authentication required"
        description={IS_DEV ? 'Sanket needs a credential. Add an API key or sign-in token in Settings, under Developers.' : 'Sign in to your account to see this.'}
        action={
          IS_DEV ? (
            <Button variant="primary" size="sm" onClick={() => navigate('/settings')}>Add credential</Button>
          ) : (
            <Button variant="primary" size="sm" onClick={() => navigate('/signin')}>Sign in</Button>
          )
        }
      />
    )
  }
  if (apiError?.isUnavailable) {
    return (
      <EmptyState
        className={className}
        icon={<Unplug />}
        title="Sanket is not reachable"
        description={IS_DEV ? 'Sanket is not answering right now. Try again in a moment, or check the connection address in Settings.' : 'Sanket is not answering right now. Try again in a moment.'}
        action={onRetry ? <Button size="sm" onClick={onRetry}>Try again</Button> : undefined}
      />
    )
  }
  return (
    <EmptyState
      className={className}
      icon={<CircleX />}
      title="Something went wrong"
      description={errorMessage(error)}
      action={onRetry ? <Button size="sm" onClick={onRetry}>Try again</Button> : undefined}
    />
  )
}
