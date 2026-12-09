import { ArrowRight, Search, SlidersHorizontal } from 'lucide-react'
import { motion } from 'motion/react'
import { useState, type FormEvent } from 'react'
import { cn } from '@/lib/cn'

interface HeroHeadingProps {
  greeting: string
  name: string | null
}

/** The page title: a compact greeting, so the search and the listings start near the top. */
export function HeroHeading({ greeting, name }: HeroHeadingProps) {
  return (
    <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.025em] text-fg sm:text-[28px]">
      {greeting}
      {name ? `, ${name}` : ''}
    </h1>
  )
}

interface HeroSearchProps {
  onSearch: (query: string) => void
  onToggleFilters?: () => void
  filtersActive?: boolean
}

export function HeroSearch({ onSearch, onToggleFilters, filtersActive = false }: HeroSearchProps) {
  const [value, setValue] = useState('')
  const [focused, setFocused] = useState(false)
  const submit = (event: FormEvent) => {
    event.preventDefault()
    onSearch(value)
  }
  return (
    <form role="search" onSubmit={submit} className="relative">
      <motion.div
        animate={{ boxShadow: focused ? '0 0 0 4px rgb(184 243 107 / 0.08), 0 0 40px -12px rgb(184 243 107 / 0.35)' : '0 0 0 0 rgb(0 0 0 / 0)' }}
        className={cn(
          'flex h-[56px] items-center gap-3 rounded-full border bg-surface pl-5 pr-2 transition-colors',
          focused ? 'border-accent/45' : 'border-line-strong',
        )}
      >
        <Search className="size-[22px] shrink-0 text-accent" strokeWidth={2.2} />
        <input
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          placeholder="Try “remote Python backend” or describe your next role"
          aria-label="Search jobs with keywords or natural language"
          className="h-full min-w-0 flex-1 bg-transparent text-[16px] text-fg outline-none sm:text-[17px]"
        />
        <button
          type="submit"
          aria-label="Search"
          disabled={!value.trim()}
          className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full bg-accent px-3.5 text-[13.5px] font-semibold text-accent-ink transition-[background,opacity] hover:bg-accent-strong disabled:opacity-60"
        >
          <span className="hidden sm:inline">Search</span>
          <ArrowRight className="size-4" />
        </button>
        {onToggleFilters ? (
          <button
            type="button"
            onClick={onToggleFilters}
            aria-label="Show filters"
            aria-pressed={filtersActive}
            className={cn('grid size-10 shrink-0 place-items-center rounded-full transition-colors hover:bg-elevated', filtersActive ? 'text-accent' : 'text-fg-2')}
          >
            <SlidersHorizontal className="size-5" />
          </button>
        ) : null}
      </motion.div>
    </form>
  )
}
