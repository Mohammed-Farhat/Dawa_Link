// Steps in the browser that several tests share. They find things the way a person does:
// by the words on the screen, all of which live in src/strings/en.ts.

import { expect, type Page } from '@playwright/test'
import { strings } from '../../src/strings/en'
import type { Account, Shelf } from './api'

/** Logs a client or a pharmacist in through the login page. */
export async function logInAs(page: Page, account: Account, path = '/login'): Promise<void> {
  await page.goto(path)
  await page.getByLabel(strings.login.email, { exact: true }).fill(account.email)
  await page.getByLabel(strings.login.password, { exact: true }).fill(account.password)
  await page.getByRole('button', { name: strings.login.submit, exact: true }).click()
  await expect(page).not.toHaveURL(/\/login/)
}

/**
 * Reserves one pack of `shelf.productName` at `shelf.pharmacyName` through the search page
 * and the reserve sheet (docs/03 CS-5, CS-6), and returns the order number on the ticket.
 */
export async function reserveAt(page: Page, shelf: Shelf): Promise<string> {
  await page.goto('/search')
  const box = page.getByLabel(strings.search.label, { exact: true })
  await box.fill(shelf.productName)
  await box.press('Enter')

  // A row is a link to the box's page. A pharmacy may sit under "See all N pharmacies".
  const row = page.getByRole('link').filter({ hasText: shelf.pharmacyName }).first()
  const seeAll = page.getByRole('button', { name: /^See all \d+ pharmacies$/ }).first()
  await expect(row.or(seeAll).first()).toBeVisible()
  if (!(await row.isVisible()) && (await seeAll.isVisible())) await seeAll.click()
  await row.click()

  await page.getByRole('button', { name: strings.offer.reserve, exact: true }).click()
  // Days of use unknown: one day, with the expiry pointed out (R-F2).
  await page.getByRole('button', { name: strings.search.notSure, exact: true }).click()
  const submit = page.getByRole('button', { name: strings.reserve.submit(1), exact: true })
  await expect(submit).toBeEnabled()
  await submit.click()

  await expect(page).toHaveURL(/\/reservations\//)
  const ref = page.locator('.ticket__ref')
  await expect(ref).toHaveText(/^R-[A-Z0-9]{6}$/)
  return (await ref.textContent())!.trim()
}
