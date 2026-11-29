export const ABOUT_PATH = '/about'
export const CONTACT_PATH = '/contact'
export const PRIVACY_PATH = '/privacy'
export const TERMS_PATH = '/terms'

export interface FooterLink {
  to: string
  label: string
}

/** The pages every visitor can read without an account, in the order the footer lists them. */
export const FOOTER_LINKS: readonly FooterLink[] = [
  { to: ABOUT_PATH, label: 'About' },
  { to: CONTACT_PATH, label: 'Contact' },
  { to: PRIVACY_PATH, label: 'Privacy Policy' },
  { to: TERMS_PATH, label: 'Terms' },
]
