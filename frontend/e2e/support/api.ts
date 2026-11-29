// Setting up what a test needs through the API, where clicking through the website would
// only make the test slower and test the same thing twice. What a test is *about* is
// always done in the browser.

import { request, type APIRequestContext } from '@playwright/test'
import { env, newEmail, newPassword } from './env'
import { tokenOf, waitForLink } from './mail'

/** A request context that looks like our website to the API: a change must carry the
 * website's Origin (docs/06 §2.1, `OriginCheckMiddleware`). */
export async function apiContext(token?: string): Promise<APIRequestContext> {
  return request.newContext({
    baseURL: `${env.apiUrl}/api/v1/`,
    extraHTTPHeaders: {
      Origin: env.webUrl,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  })
}

async function ok<T>(response: Awaited<ReturnType<APIRequestContext['get']>>, what: string): Promise<T> {
  if (!response.ok()) throw new Error(`${what}: the API answered ${response.status()} ${await response.text()}`)
  const text = await response.text()
  return (text ? JSON.parse(text) : undefined) as T
}

export type District = { id: number; name: string; governorate: string; lat: number; lon: number }

export async function districts(): Promise<District[]> {
  const api = await apiContext()
  try {
    return await ok<District[]>(await api.get('districts'), 'GET /districts')
  } finally {
    await api.dispose()
  }
}

export async function logIn(email: string, password: string, totpCode?: string): Promise<string> {
  const api = await apiContext()
  try {
    const body = await ok<{ token: string }>(
      await api.post('auth/login', { data: { email, password, ...(totpCode ? { totp_code: totpCode } : {}) } }),
      `log in as ${email}`,
    )
    return body.token
  } finally {
    await api.dispose()
  }
}

async function confirm(email: string): Promise<void> {
  const link = await waitForLink(email, '/verify-email')
  const api = await apiContext()
  try {
    await ok(await api.post('auth/verify-email', { data: { token: tokenOf(link) } }), 'confirm the email')
  } finally {
    await api.dispose()
  }
}

export type Account = { email: string; password: string }

/** Eight digits after 71, used by no other pharmacy (a phone is unique, R-AU). */
function newLebanesePhone(): string {
  return `+96171${String(Math.floor(Math.random() * 1e6)).padStart(6, '0')}`
}

/** A pharmacy registration with a confirmed email: it is now in the admins' queue. */
export async function newPendingPharmacy(): Promise<Account & { name: string }> {
  const [district] = await districts()
  const stamp = Date.now().toString(36).toUpperCase()
  const name = `E2E Pharmacy ${stamp}`
  const account = { email: newEmail('pharmacy'), password: newPassword() }
  const everyDay = [0, 1, 2, 3, 4, 5, 6].map((weekday) => ({ weekday, open: '08:00', close: '22:00' }))
  const api = await apiContext()
  try {
    await ok(
      await api.post('auth/register/pharmacy', {
        data: {
          ...account,
          accept_terms: true,
          pharmacy: {
            name,
            license_number: `E2E${stamp}`.slice(0, 20),
            phone: newLebanesePhone(),
            address: 'Main street, test building',
            district_id: district.id,
            location: { lat: district.lat, lon: district.lon },
            hours: everyDay,
          },
        },
      }),
      'register a pharmacy',
    )
  } finally {
    await api.dispose()
  }
  await confirm(account.email)
  return { ...account, name }
}

export type Shelf = { pharmacyName: string; district: string; productName: string }

/**
 * A medicine that `pharmacyEmail` lists for clients now, with at least `packs` packs on
 * its shelf, so a test can reserve it there. Read from the pharmacy's own listings.
 */
export async function listedAt(pharmacyEmail: string, packs = 1): Promise<Shelf> {
  const token = await logIn(pharmacyEmail, env.demoPassword)
  const api = await apiContext(token)
  try {
    const me = await ok<{ name: string; district: string }>(await api.get('pharmacy/me'), 'GET /pharmacy/me')
    const page = await ok<{ items: InventoryItem[] }>(
      await api.get('pharmacy/inventory', { params: { zone: 'NEAR_EXPIRY', limit: 50 } }),
      'GET /pharmacy/inventory',
    )
    const item = page.items.find((one) => one.visible && one.qty_available >= packs)
    if (!item) throw new Error(`${pharmacyEmail} lists no medicine with ${packs} packs: prepare the demo data again.`)
    return { pharmacyName: me.name, district: me.district, productName: item.product.name }
  } finally {
    await api.dispose()
  }
}

type InventoryItem = { visible: boolean; qty_available: number; product: { name: string } }

/**
 * A demo client (`client01` to `client06`, made by `prepare_db` in demo mode). Tests use
 * them instead of signing up: the API allows 5 sign-ups an hour from one network address
 * (R-AU5, N-18), and only the sign-up test needs a new account.
 */
export function demoClient(number: 1 | 2 | 3 | 4 | 5 | 6): Account {
  return { email: `client0${number}@demo.dawalink.test`, password: env.demoPassword }
}
