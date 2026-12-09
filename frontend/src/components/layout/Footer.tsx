import { Link } from 'react-router'
import { cn } from '@/lib/cn'
import { FOOTER_LINKS } from './publicLinks'

/** The one footer every page carries: the name and the four public pages, nothing else. */
export function Footer({ className }: { className?: string }) {
  return (
    <footer className={cn('flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t border-line px-4 py-5 text-[13px] text-subtle sm:px-6 lg:px-10', className)}>
      <span className="font-medium text-muted">Sanket</span>
      <nav aria-label="Footer">
        <ul className="flex flex-wrap gap-x-5 gap-y-1.5">
          {FOOTER_LINKS.map((link) => (
            <li key={link.to}>
              <Link to={link.to} className="tap-target transition-colors hover:text-fg">
                {link.label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </footer>
  )
}
