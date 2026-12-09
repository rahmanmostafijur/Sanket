import { X } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { Button } from '@/components/ui/Button'
import { dismissOnboarding, shouldShowOnboarding } from '@/lib/onboarding'

const STEPS: readonly { to: string; label: string; hint: string }[] = [
  { to: '/profile', label: 'Import from your CV', hint: 'Fill your profile sections from a PDF or DOCX, then review them.' },
  { to: '/profile/personal', label: 'Fill in your profile', hint: 'Add your details, experience and skills.' },
  { to: '/discover', label: 'Browse jobs', hint: 'Search every listed job, with filters.' },
]

/** Three first steps for a new account. Shown after a fresh sign-up until it is dismissed on this browser. */
export function OnboardingCard({ onDismiss }: { onDismiss?: () => void }) {
  const [open, setOpen] = useState(shouldShowOnboarding)
  if (!open) return null
  const dismiss = () => {
    dismissOnboarding()
    setOpen(false)
    onDismiss?.()
  }
  return (
    <section aria-label="Get started" className="rounded-[14px] border border-accent/20 bg-accent/[0.04] p-5 sm:p-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-[16px] font-semibold text-fg">Welcome to Sanket</h2>
          <p className="mt-1 text-[13.5px] text-muted">Three steps to get matches scored against your own profile.</p>
        </div>
        <Button size="icon-sm" variant="ghost" aria-label="Dismiss" title="Dismiss" onClick={dismiss}>
          <X />
        </Button>
      </div>
      <ol className="mt-4 grid gap-3 sm:grid-cols-3">
        {STEPS.map((step, index) => (
          <li key={step.to} className="rounded-xl border border-line bg-surface/60 p-4">
            <p className="text-[12px] font-medium text-subtle">Step {index + 1}</p>
            <Link to={step.to} className="tap-target mt-1 block text-[14px] font-semibold text-accent hover:underline">
              {step.label}
            </Link>
            <p className="mt-1 text-[13px] leading-relaxed text-muted">{step.hint}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}
