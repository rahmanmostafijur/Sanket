/** The first stop for keyboard users: it jumps past the navigation to the page content. */
export function SkipLink() {
  return (
    <a
      href="#main"
      onClick={(event) => {
        // Move focus as well as scroll, so the next Tab starts inside the page.
        const main = document.getElementById('main')
        if (!main) return
        event.preventDefault()
        main.focus()
        main.scrollIntoView()
      }}
      className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-accent focus:px-4 focus:py-2.5 focus:text-body/[1.4286] focus:font-semibold focus:text-accent-ink"
    >
      Skip to content
    </a>
  )
}
