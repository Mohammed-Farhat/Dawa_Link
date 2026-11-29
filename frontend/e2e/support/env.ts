// Where the end-to-end tests find the running stack, and the few secrets they need.
//
// Every value has the local default of `docker compose up` (docs/12 §2). A value is read
// from the environment first, then from the repository's own `.env` (the file
// docker compose reads), so `npm run e2e` works with no extra setup. Nothing here is
// ever written to a tracked file: the repository is public.

import { existsSync, readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const dotEnvPath = resolve(here, '..', '..', '..', '.env')

function readDotEnv(): Record<string, string> {
  if (!existsSync(dotEnvPath)) return {}
  const values: Record<string, string> = {}
  for (const line of readFileSync(dotEnvPath, 'utf-8').split(/\r?\n/)) {
    const match = /^([A-Z][A-Z0-9_]*)=(.*)$/.exec(line.trim())
    if (match) values[match[1]] = match[2].replace(/^"(.*)"$/, '$1')
  }
  return values
}

const dotEnv = readDotEnv()

function setting(name: string, fallback = ''): string {
  return process.env[name] || dotEnv[name] || fallback
}

export const env = {
  /** The website (the dev server or the `web` container: both listen on 5173). */
  webUrl: setting('E2E_WEB_URL', 'http://localhost:5173'),
  /** The API, as the website reaches it. */
  apiUrl: setting('E2E_API_URL', setting('VITE_API_URL', 'http://localhost:8000')),
  /** mailpit, the local mail catcher: every confirmation link is read from it. */
  mailUrl: setting('E2E_MAIL_URL', 'http://localhost:8025'),
  /** The one password of the demo accounts (`prepare_db` sets it in demo mode). */
  demoPassword: setting('DEMO_ACCOUNTS_PASSWORD'),
  /** An admin made with `python -m dawalink.ops.create_admin`. Optional: without it the
   * admin's test is skipped, never failed. */
  admin: {
    email: setting('E2E_ADMIN_EMAIL'),
    password: setting('E2E_ADMIN_PASSWORD'),
    totpSecret: setting('E2E_ADMIN_TOTP_SECRET'),
  },
}

/** A password every sign-up accepts: 10 characters with a capital, a small letter, a
 * number and a symbol, and not a common one (R-AU1). Made fresh for each run. */
export function newPassword(): string {
  return `E2e-${Math.random().toString(36).slice(2, 10)}-Qz7!`
}

/** An email nobody has used, in the demo accounts' own domain (never a real mailbox). */
export function newEmail(role: 'client' | 'pharmacy'): string {
  return `e2e-${role}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@demo.dawalink.test`
}
