const PAD = 2

function twoDigits(value: number): string {
  return String(value).padStart(PAD, '0')
}

/** `sanket-export-YYYYMMDD.json`, with the date in the browser's own time zone. */
export function exportFileName(date: Date): string {
  const day = `${date.getFullYear()}${twoDigits(date.getMonth() + 1)}${twoDigits(date.getDate())}`
  return `sanket-export-${day}.json`
}

/** A JSON document as a file the browser can save. */
export function jsonBlob(data: unknown): Blob {
  return new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
}

/** Starts a browser download of the blob through an object URL, which is released once the click is handled. */
export function downloadBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  link.hidden = true
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}
