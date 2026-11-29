// Degraded mode (docs/01 C15, docs/09 FX-1): with the assistant switched off or out of
// budget, the chat says so and everything else keeps working. The local stack runs with
// LLM_PROVIDER=none by default, so this costs nothing.

import { expect, test } from '@playwright/test'
import { strings } from '../src/strings/en'
import { demoClient } from './support/api'
import { env } from './support/env'
import { logInAs } from './support/pages'

test('with the assistant off, the chat says so and Search still answers', async ({ page }) => {
  test.skip(process.env.LLM_PROVIDER !== undefined && process.env.LLM_PROVIDER !== 'none', 'A real model is on.')
  test.skip(!env.demoPassword, 'DEMO_ACCOUNTS_PASSWORD is empty: the demo clients cannot log in.')
  await logInAs(page, demoClient(4))

  await page.goto('/assistant')
  // The AI notice is always there (docs/11 §6).
  await expect(page.getByText(strings.chat.aiNotice)).toBeVisible()
  await page.getByLabel(strings.chat.messageLabel, { exact: true }).fill('I need Panadol')
  await page.getByRole('button', { name: strings.chat.send, exact: true }).click()
  await expect(page.getByText(strings.banner.degraded).first()).toBeVisible()

  await page.goto('/search')
  await page.getByLabel(strings.search.label, { exact: true }).fill('pa')
  await expect(page.getByRole('status').filter({ hasText: /in stock for "pa"/ })).toBeAttached()
})
