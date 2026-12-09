import { useEffect, useRef, useState, type ReactNode } from 'react'

/**
 * The right column of the Overview. From the xl breakpoint it stays in view while the job list
 * scrolls and is capped to the space under the header, so a tall column scrolls inside itself and
 * every card stays reachable. Below xl it is a plain stacked block: no sticky, no cap, no inner scroll.
 *
 * It takes a tab stop only while it really overflows, so a keyboard can scroll it with the arrow keys
 * and nothing is added to the tab order when everything already fits.
 */
export function IntelColumn({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLElement>(null)
  const [scrolls, setScrolls] = useState(false)

  useEffect(() => {
    const node = ref.current
    if (!node) return
    const measure = () => setScrolls(node.scrollHeight > node.clientHeight + 1)
    measure()
    // Without ResizeObserver (old browsers, jsdom) the one measurement above is all there is.
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(node)
    for (const child of Array.from(node.children)) observer.observe(child)
    return () => observer.disconnect()
  }, [children])

  return (
    <aside
      ref={ref}
      aria-label="Intelligence"
      tabIndex={scrolls ? 0 : undefined}
      // The 4px padding and equal negative margin leave room inside the scroll box for an inset focus ring.
      className="scroll-thin grid grid-cols-1 content-start gap-5 md:grid-cols-2 xl:sticky xl:top-[100px] xl:-m-1 xl:max-h-[calc(100dvh-116px)] xl:grid-cols-1 xl:self-start xl:overflow-y-auto xl:overscroll-contain xl:p-1 xl:focus-visible:outline-offset-[-2px]"
    >
      {children}
    </aside>
  )
}
