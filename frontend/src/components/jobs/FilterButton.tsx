import { SlidersHorizontal } from 'lucide-react'
import { Popover } from 'radix-ui'
import { useState } from 'react'
import type { Job } from '@/api/types'
import { Button } from '@/components/ui/Button'
import { Sheet, SheetClose, SheetContent, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { activeFilterCount, type JobFilters } from '@/features/jobs/filters'
import { useMediaQuery } from '@/hooks/useMediaQuery'
import { cn } from '@/lib/cn'
import { FilterPanel } from './FilterPanel'

/** Below Tailwind's `sm` breakpoint the filters open in a bottom sheet; from there up, in a popover. */
const PHONE_QUERY = '(max-width: 639px)'

interface FilterButtonProps {
  filters: JobFilters
  onChange: (filters: JobFilters) => void
  /** The jobs the filter counts are taken from. */
  jobs: readonly Job[]
  className?: string
}

/** One compact button that opens the job filters, with the number of filters in use on it. */
export function FilterButton({ filters, onChange, jobs, className }: FilterButtonProps) {
  const [open, setOpen] = useState(false)
  const phone = useMediaQuery(PHONE_QUERY)
  const active = activeFilterCount(filters)
  const panel = <FilterPanel filters={filters} onChange={onChange} jobs={jobs} className="border-0 bg-transparent p-0" />
  const button = (
    <button
      type="button"
      aria-label={active ? `Filters, ${active} active` : 'Filters'}
      className={cn(
        'relative grid size-10 shrink-0 place-items-center rounded-[10px] border bg-surface transition-colors hover:bg-elevated',
        active > 0 || open ? 'border-accent/45 text-accent' : 'border-line-strong text-fg-2 hover:text-fg',
        className,
      )}
    >
      <SlidersHorizontal className="size-4" />
      {active > 0 ? (
        <span aria-hidden className="absolute -right-1.5 -top-1.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-accent px-1 text-micro font-bold text-accent-ink ring-2 ring-bg tabular">
          {active}
        </span>
      ) : null}
    </button>
  )

  if (phone) {
    return (
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger asChild>{button}</SheetTrigger>
        <SheetContent side="bottom" showCloseButton={false} aria-describedby={undefined} className="max-h-[85dvh] rounded-t-2xl p-5">
          <SheetTitle className="sr-only">Filters</SheetTitle>
          <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">{panel}</div>
          <SheetClose asChild>
            <Button variant="primary" className="w-full">Done</Button>
          </SheetClose>
        </SheetContent>
      </Sheet>
    )
  }
  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>{button}</Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="end"
          sideOffset={8}
          collisionPadding={12}
          aria-label="Filters"
          className="scroll-thin z-50 max-h-[var(--radix-popover-content-available-height)] w-[300px] max-w-[calc(100vw-24px)] overflow-y-auto rounded-2xl border border-line-strong bg-surface-2 p-5 shadow-[var(--shadow-pop)]"
        >
          {panel}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
