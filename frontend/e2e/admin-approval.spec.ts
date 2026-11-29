// Demo scenarios 7 and 11: an admin logs in with the authenticator code and approves a
// pharmacy whose email is confirmed (docs/03 AS-1, AS-3; docs/04 SM-1, R-AU6).
//
// Needs an admin: make one with `python -m dawalink.ops.create_admin` and give the test
// E2E_ADMIN_EMAIL, E2E_ADMIN_PASSWORD and E2E_ADMIN_TOTP_SECRET (the key it shows once).
// Without them this test is skipped, never failed.

import { expect, test } from '@playwright/test'
import { strings } from '../src/strings/en'
import { newPendingPharmacy } from './support/api'
import { env } from './support/env'
import { totpCode } from './support/totp'

const a = strings.admin

test.beforeAll(() => {
  test.skip(
    !env.admin.email || !env.admin.password || !env.admin.totpSecret,
    'No admin given: set E2E_ADMIN_EMAIL, E2E_ADMIN_PASSWORD and E2E_ADMIN_TOTP_SECRET.',
  )
})

test('an admin approves a waiting pharmacy, which can then log in to its portal', async ({ page, browser }) => {
  const pharmacy = await newPendingPharmacy()

  await page.goto('/admin/login')
  await page.getByLabel(strings.login.email, { exact: true }).fill(env.admin.email)
  await page.getByLabel(strings.login.password, { exact: true }).fill(env.admin.password)
  await page.getByLabel(strings.login.code, { exact: true }).fill(totpCode(env.admin.totpSecret))
  await page.getByRole('button', { name: strings.login.submit, exact: true }).click()
  await expect(page).toHaveURL(/\/admin(?!\/login)/)

  await page.getByRole('link', { name: new RegExp(`^${a.tabs.pharmacies}`) }).first().click()
  await page.getByRole('link', { name: pharmacy.name }).or(page.getByText(pharmacy.name)).first().click()
  await page.getByRole('button', { name: a.pharmacy.approve, exact: true }).click()
  await expect(page.getByText(a.pharmacy.approved)).toBeVisible()

  // The pharmacist now sees an approved portal, not the waiting notice.
  const pharmacist = await (await browser.newContext()).newPage()
  await pharmacist.goto('/login')
  await pharmacist.getByLabel(strings.login.email, { exact: true }).fill(pharmacy.email)
  await pharmacist.getByLabel(strings.login.password, { exact: true }).fill(pharmacy.password)
  await pharmacist.getByRole('button', { name: strings.login.submit, exact: true }).click()
  await expect(pharmacist.getByText(strings.pharmacy.pending)).toHaveCount(0)
  await expect(pharmacist.getByRole('heading', { name: strings.pharmacy.counter })).toBeVisible()
})

test('a wrong authenticator code is refused like a wrong password', async ({ page }) => {
  await page.goto('/admin/login')
  await page.getByLabel(strings.login.email, { exact: true }).fill(env.admin.email)
  await page.getByLabel(strings.login.password, { exact: true }).fill(env.admin.password)
  await page.getByLabel(strings.login.code, { exact: true }).fill('000000')
  await page.getByRole('button', { name: strings.login.submit, exact: true }).click()
  await expect(page.getByText(strings.login.wrongWithCode)).toBeVisible()
})
