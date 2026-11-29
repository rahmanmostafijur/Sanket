import { useLayoutEffect } from 'react'

/**
 * While the calling page is mounted, asks the browser to send no Referer header, so a one-time link
 * carried in the address bar is never passed on through a request or an outgoing link.
 */
export function useNoReferrer(): void {
  useLayoutEffect(() => {
    const meta = document.createElement('meta')
    meta.name = 'referrer'
    meta.content = 'no-referrer'
    document.head.appendChild(meta)
    return () => meta.remove()
  }, [])
}
