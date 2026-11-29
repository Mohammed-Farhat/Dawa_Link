// Demo scenario: a new client signs up, confirms the email and logs in (docs/03 CS-2 to
// CS-4, R-AU4). The confirmation link logs nobody in: the person logs in after it
// (BLD-D49).

import { expect, test } from '@playwright/test'
import { strings } from '../src/strings/en'
import { districts } from './support/api'
import { newEmail, newPassword } from './support/env'
import { waitForLink } from './support/mail'

const s = strings.signUp

test('a new client signs up, confirms the email and logs in', async ({ page }) => {
  const email = newEmail('client')
  const password = newPassword()
  const [district] = await districts()

  await page.goto('/signup')
  await page.getByLabel(s.firstName, { exact: true }).fill('Rana')
  await page.getByLabel(s.lastName, { exact: true }).fill('Haddad')
  await page.getByLabel(s.birthDate, { exact: true }).fill('1992-05-14')
  await page.getByLabel(s.email, { exact: true }).fill(email)
  await page.getByLabel(s.password, { exact: true }).fill(password)

  // Where the client lives: an area, never a guess from a point (docs/04 R-S2).
  await page.getByRole('radio', { name: strings.where.area }).click()
  await page.getByLabel(s.governorate, { exact: true }).selectOption({ label: district.governorate })
  await page.getByLabel(s.district, { exact: true }).selectOption({ label: district.name })

  await page.getByLabel(s.terms).check()
  await page.getByRole('button', { name: s.submit, exact: true }).click()

  // Always the same answer, whatever the email (R-AU7).
  await expect(page.getByRole('heading', { name: strings.checkEmail.title })).toBeVisible()

  // The link from the email (mailpit) confirms, and logs nobody in.
  await page.goto(await waitForLink(email, '/verify-email'))
  await expect(page.getByText(strings.verify.done)).toBeVisible()

  await page.getByRole('link', { name: strings.verify.logIn, exact: true }).click()
  await page.getByLabel(strings.login.email, { exact: true }).fill(email)
  await page.getByLabel(strings.login.password, { exact: true }).fill(password)
  await page.getByRole('button', { name: strings.login.submit, exact: true }).click()

  await expect(page.getByRole('heading', { name: strings.home.title })).toBeVisible()
  // A confirmed email: no banner asking to confirm it.
  await expect(page.getByText(strings.banner.unverified)).toHaveCount(0)
})

test('a wrong password is refused without saying whether the email exists', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel(strings.login.email, { exact: true }).fill(newEmail('client'))
  await page.getByLabel(strings.login.password, { exact: true }).fill(newPassword())
  await page.getByRole('button', { name: strings.login.submit, exact: true }).click()
  await expect(page.getByText(strings.errors.INVALID_CREDENTIALS)).toBeVisible()
  await expect(page).toHaveURL(/\/login/)
})
