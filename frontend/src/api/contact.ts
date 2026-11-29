import { apiRequest, type ApiConfig } from './client'
import type { MessageOut } from './types'

/** What the contact form sends. `website` is a hidden field that people never fill in; bots do. */
export interface ContactMessage {
  name: string
  email: string
  subject: string
  message: string
  website: string
}

/** Sends a message to the owner. No sign-in is needed; a 401 here is never a lost session. */
export function sendContactMessage(config: ApiConfig, body: ContactMessage): Promise<MessageOut> {
  return apiRequest(config, '/contact', { method: 'POST', body, reportUnauthorized: false })
}
