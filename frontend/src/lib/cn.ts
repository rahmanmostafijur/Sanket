import { clsx, type ClassValue } from 'clsx'
import { extendTailwindMerge } from 'tailwind-merge'

/** The named font sizes of the type scale in index.css; without them a later colour class would replace a size class. */
const FONT_SIZES = ['micro', 'caption', 'label', 'body', 'lead', 'subhead', 'subtitle', 'heading', 'title', 'display', 'display-lg']

const twMerge = extendTailwindMerge({ extend: { theme: { text: FONT_SIZES } } })

/** Join class names, letting later Tailwind utilities override earlier ones. */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}
