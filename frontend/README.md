# The website

**In short:** one website with three sides (client, pharmacy, admin), in React and
TypeScript with Mantine. It holds no rule of its own: every price, limit, fit and deadline
comes from the API, and a tap sends an ID that the API checks again. In Docker it is built
once and served by nginx at http://localhost:5173.

How it looks and behaves is in [`docs/11_ui_design.md`](../docs/11_ui_design.md); what each
screen does, screen by screen, is in [`docs/03_user_flows.md`](../docs/03_user_flows.md).

## What a user sees

| Side | Who | Main screens | Code |
|---|---|---|---|
| **Client** | Someone who needs a medicine | Home (what needs them now), Search, My medicines, **Ask DawaLink** (the assistant's chat with its cards), the pickup ticket, a request's page | [`src/features/client/`](src/features/client/) |
| **Pharmacy** | A pharmacist | Today (type an order number, [Picked up] or [Not available], asks from DawaLink), Inventory and stock files, Listings, Settings | [`src/features/pharmacy/`](src/features/pharmacy/) |
| **Admin** | DawaLink's team | Pharmacy approvals, clients, escalations and replies, reported answers, the audit log, Health (costs, limits, alerts) | [`src/features/admin/`](src/features/admin/) |

**The assistant's screen** is [`src/features/client/assistant/`](src/features/client/assistant/):
`AssistantPage.tsx` is the chat, and `Cards.tsx` draws each kind of card from the stored
proposal the API returns. The chat always shows the line "You're chatting with an AI
assistant, not a pharmacist."

## The code

| Folder | What it holds |
|---|---|
| [`src/api/`](src/api/) | The API client, the session, the chat's stream. `schema.d.ts` is generated from [`docs/openapi.json`](../docs/openapi.json), so the website's types are the API's. |
| [`src/app/`](src/app/) | The routes and the frame around every page |
| [`src/components/`](src/components/) | Shared parts: the layout, the pager, error and loading states |
| [`src/features/`](src/features/) | One folder per side, as above |
| [`src/strings/`](src/strings/) | Every sentence the website shows, in one file |
| [`src/theme/`](src/theme/) | Colours and type |

## Commands

The website needs [Node.js](https://nodejs.org/) 24. Inside `frontend/`:

| Task | Command |
|---|---|
| Install | `npm install` |
| Tests (pages and components against a pretend API, with accessibility checks) | `npm test` |
| Lint and type check | `npm run lint` and `npm run typecheck` |
| Build | `npm run build` |
| Run with live reload (stop the container first: `docker compose stop web`) | `npm run dev` |
| Regenerate the API's types after the API changes | `npm run gen:api` |

The tests sit beside the code they test (`*.test.tsx`). They check what a page shows and
does; they do not drive a real browser against the real API.
