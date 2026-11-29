// Demo scenarios 12 and 15: search and reserve without the assistant, then cancel
// (docs/03 CS-5, CS-6, CS-10). A reservation is instant: no pharmacy confirms it
// (docs/04 SM-5).

import { expect, test } from '@playwright/test'
import { strings } from '../src/strings/en'
import { demoClient, listedAt } from './support/api'
import { env } from './support/env'
import { logInAs, reserveAt } from './support/pages'

test.beforeAll(() => {
  test.skip(!env.demoPassword, 'DEMO_ACCOUNTS_PASSWORD is empty: the demo pharmacies cannot log in.')
})

test('a client finds a medicine, reserves it, sees the ticket and cancels it @phone', async ({ page }) => {
  const shelf = await listedAt('pharmacy01@demo.dawalink.test')
  await logInAs(page, demoClient(1))

  const ref = await reserveAt(page, shelf)

  // The ticket: what the client shows at the counter (docs/11 §5).
  await expect(page.getByText(strings.ticket.orderNumber)).toBeVisible()
  await expect(page.getByText(shelf.pharmacyName).first()).toBeVisible()

  // It is on Home, with the same order number.
  await page.goto('/')
  await expect(page.getByText(ref)).toBeVisible()

  // Cancelling is free, and the ticket then says so.
  await page.getByRole('region', { name: new RegExp(ref) }).getByRole('link', { name: strings.home.showAtCounter }).click()
  await page.getByRole('button', { name: strings.ticket.cancel, exact: true }).click()
  await page.getByRole('button', { name: strings.ticket.cancelConfirm, exact: true }).click()
  await expect(page.getByText(strings.ticket.ended.CANCELLED_BY_CLIENT).first()).toBeVisible()
})

test('a name nobody stocks says so and offers the assistant @phone', async ({ page }) => {
  await logInAs(page, demoClient(2))
  await page.goto('/search')
  const typed = 'Zzqx'
  await page.getByLabel(strings.search.label, { exact: true }).fill(typed)
  await expect(page.getByText(strings.search.nothingInStock(typed))).toBeVisible()
  await expect(page.getByRole('button', { name: strings.search.askToFind })).toBeVisible()
})
