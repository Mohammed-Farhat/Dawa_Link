# End-to-end tests (Playwright)

A real browser drives the website against the running local stack, as a client, a
pharmacist and an admin would. They cover the demo scenarios that cross the three sides
(`docs/01` §6): what the component tests (`npm test`) can't show, because those run each
page alone with a pretend API.

| File | What it shows | Demo scenarios |
|---|---|---|
| `client-signup.spec.ts` | Sign up, confirm the email from mailpit, log in; a wrong password says nothing about the email | 1 |
| `search-reserve.spec.ts` | Search, open a pharmacy's box, reserve, see the ticket and Home, cancel; a name nobody stocks | 12, 15 |
| `pharmacy-counter.spec.ts` | The pharmacy types the order number, presses [Picked up] and [Not available]; the client's tickets follow | 3 |
| `admin-approval.spec.ts` | An admin logs in with the authenticator code and approves a waiting pharmacy, which then sees its counter | 7, 11 |
| `assistant-off.spec.ts` | With the assistant switched off, the chat says so and Search still answers (degraded mode) | 15 |

Nothing here calls a paid service: the local stack runs with `LLM_PROVIDER=none`.

## Run them

1. Start the stack at the repository's root, with the demo data:

   ```
   docker compose up --build -d
   ```

   `.env` needs `APP_SECRET_KEY` and `DEMO_ACCOUNTS_PASSWORD` (see `.env.example`).
   The tests read `.env` themselves: nothing else to set.

2. Once, inside `frontend/`: `npm install`, then either download Playwright's browser
   (`npx playwright install chromium`) or use one already on the computer by setting
   `E2E_BROWSER_CHANNEL=msedge` (or `chrome`).

3. Inside `frontend/`:

   ```
   npm run e2e
   ```

   A failed test keeps a trace and a screenshot: `npx playwright show-report e2e-report`.

## The admin's test

It needs an admin, made with the command (`CLAUDE.md` §6):

```
uv run --env-file ../.env python -m dawalink.ops.create_admin --email admin@example.org --name "E2E Admin"
```

Give the tests what it asked for and showed, in your shell or in `.env` (never in a
tracked file: the repository is public):

```
E2E_ADMIN_EMAIL=admin@example.org
E2E_ADMIN_PASSWORD=...
E2E_ADMIN_TOTP_SECRET=...   # the key it showed once, for an authenticator app
```

Without them the admin's test is skipped, not failed.

## Good to know

- **The tests change the local database.** Each run signs up new clients and a new
  pharmacy (emails `e2e-…@demo.dawalink.test`), and reserves demo stock: one pack it
  hands over and one it marks not available leave `pharmacy01`'s shelf. Run
  `prepare_db` again for fresh demo data whenever you like.
- They run one at a time (`workers: 1`): they share the demo pharmacies.
- **Two runs an hour at most** with the sign-up test and the admin's test: each run makes
  two real sign-ups, and the API allows 5 an hour from one network address (`04` R-AU5).
  The other tests log in as the demo clients (`client01` to `client04`) instead.
  `npx playwright test --grep-invert "signs up|approves"` runs them alone, as often as you like.
- The tests tagged `@phone` also run at a phone's size (`--project=phone`), where the
  menu is at the bottom: `npx playwright test` runs both sizes.
- Other addresses: `E2E_WEB_URL` (default `http://localhost:5173`), `E2E_API_URL`
  (`VITE_API_URL`, else `http://localhost:8000`), `E2E_MAIL_URL` (`http://localhost:8025`).
- Every word a test looks for comes from `src/strings/en.ts`, so a wording change there
  doesn't break a test.
