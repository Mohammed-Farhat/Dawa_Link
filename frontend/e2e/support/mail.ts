// Reads the emails the worker sent from mailpit, the local mail catcher (docs/12 §2).
// mailpit's own API: https://mailpit.axllent.org/docs/api-v1/

import { env } from './env'

type Summary = { ID: string; To: { Address: string }[]; Subject: string }

async function messagesTo(email: string): Promise<Summary[]> {
  const query = encodeURIComponent(`to:"${email}"`)
  const response = await fetch(`${env.mailUrl}/api/v1/search?query=${query}`)
  if (!response.ok) throw new Error(`mailpit answered ${response.status}: is it running at ${env.mailUrl}?`)
  const body = (await response.json()) as { messages: Summary[] }
  return body.messages
}

async function textOf(id: string): Promise<string> {
  const response = await fetch(`${env.mailUrl}/api/v1/message/${id}`)
  if (!response.ok) throw new Error(`mailpit answered ${response.status} for message ${id}`)
  const body = (await response.json()) as { Text: string; HTML: string }
  return `${body.Text}\n${body.HTML}`
}

/**
 * Waits for an email to `email` that holds a link to `path` (for example
 * "/verify-email"), and returns that link. The worker sends emails from its clock check,
 * every few seconds, so this polls for up to `timeoutMs`.
 */
export async function waitForLink(email: string, path: string, timeoutMs = 45_000): Promise<string> {
  const pattern = new RegExp(`https?://[^\\s"'<>]+${path.replace(/[/]/g, '\\/')}\\?token=[A-Za-z0-9_\\-.~%]+`)
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    for (const message of await messagesTo(email)) {
      const found = pattern.exec(await textOf(message.ID))
      if (found) return found[0].replace(/&amp;/g, '&')
    }
    await new Promise((done) => setTimeout(done, 1_000))
  }
  throw new Error(`No email with a ${path} link reached ${email} within ${timeoutMs / 1000} s. Is the worker running?`)
}

/** The token of a link, for setting up an account through the API. */
export function tokenOf(link: string): string {
  const token = new URL(link).searchParams.get('token')
  if (!token) throw new Error(`No token in ${link}`)
  return token
}
