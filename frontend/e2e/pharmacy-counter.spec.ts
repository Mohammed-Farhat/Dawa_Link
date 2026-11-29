// Demo scenario 3: the pharmacy's counter (docs/03 PS-3, PS-4). The client shows the
// order number; the pharmacist types it, then presses [Picked up] or [Not available].

import { expect, test, type Page } from '@playwright/test'
import { strings } from '../src/strings/en'
import { demoClient, listedAt } from './support/api'
import { env } from './support/env'
import { logInAs, reserveAt } from './support/pages'

const p = strings.pharmacy
const PHARMACY = 'pharmacy01@demo.dawalink.test'

test.beforeAll(() => {
  test.skip(!env.demoPassword, 'DEMO_ACCOUNTS_PASSWORD is empty: the demo pharmacies cannot log in.')
})

async function findAtCounter(page: Page, ref: string): Promise<void> {
  await page.goto('/pharmacy')
  await page.getByLabel(p.orderNumber, { exact: true }).fill(ref)
  await page.getByRole('button', { name: p.find, exact: true }).click()
  await expect(card(page, ref)).toBeVisible()
}

/** The card the counter found: an article named after its order number. */
function card(page: Page, ref: string) {
  return page.getByRole('article', { name: p.reservation(ref) })
}

/** [Picked up]. A confirmation step may stand before it (a review proposed one): accepted. */
async function pressPickedUp(page: Page, ref: string): Promise<void> {
  await card(page, ref).getByRole('button', { name: p.pickedUp, exact: true }).click()
  const confirm = page.getByRole('button', { name: /^Confirm picked up$/ })
  if (await confirm.isVisible({ timeout: 1_000 }).catch(() => false)) await confirm.click()
}

test('the pharmacy hands one reservation over and marks another not available', async ({ browser }) => {
  // Two packs of the same medicine at the same pharmacy, reserved one at a time.
  const shelf = await listedAt(PHARMACY, 2)
  const clientPage = await (await browser.newContext()).newPage()
  await logInAs(clientPage, demoClient(3))
  const handedOver = await reserveAt(clientPage, shelf)
  const missing = await reserveAt(clientPage, shelf)

  const counter = await (await browser.newContext()).newPage()
  await logInAs(counter, { email: PHARMACY, password: env.demoPassword })

  await findAtCounter(counter, handedOver)
  await pressPickedUp(counter, handedOver)
  await expect(counter.getByText(p.pickedUpDone(handedOver))).toBeVisible()

  await findAtCounter(counter, missing)
  await card(counter, missing).getByRole('button', { name: p.notAvailable, exact: true }).click()
  await counter.getByRole('button', { name: p.confirmNotAvailable, exact: true }).click()
  await expect(counter.getByText(p.notAvailableDone(missing))).toBeVisible()

  // The client's tickets say what happened, without a reload of the app's data by hand.
  await clientPage.goto('/medicines')
  await clientPage.getByRole('tab', { name: strings.medicines.history }).or(clientPage.getByRole('button', { name: strings.medicines.history })).first().click()
  await expect(clientPage.getByText(handedOver)).toBeVisible()
  await expect(clientPage.getByText(missing)).toBeVisible()
})

test('a number that is not this pharmacy\'s finds nothing', async ({ page }) => {
  await logInAs(page, { email: PHARMACY, password: env.demoPassword })
  await page.goto('/pharmacy')
  await page.getByLabel(p.orderNumber, { exact: true }).fill('R-ZZZZZZ')
  await page.getByRole('button', { name: p.find, exact: true }).click()
  await expect(page.getByText(p.noSuchNumber('R-ZZZZZZ'))).toBeVisible()
})
