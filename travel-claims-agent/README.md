# Travel claims agent

An AI agent that works a queue of travel insurance claims. It reads each claim, checks it against the policy terms, then approves, declines or refers it, and explains why. A person signs off every payout over $1,500.

![The claims queue](images/queue.png)

![A payout held for sign-off](images/claim.png)

## How it works

- **Agent** (`agent/`): LangChain with any tool-using model on OpenRouter. It has four tools: read the claim, read the policy, record a decision and pay. Each tool is tied to the one claim being worked.
- **API** (`backend/`): FastAPI and SQLite. It holds the claims and enforces the payment rules.
- **Dashboard** (`dashboard/`): React and TypeScript. It shows the queue, the agent's activity as it happens, its reasons, and the sign-off form.

## Design choices

- **The limit is in code, not in the prompt.** The API refuses to pay more than $1,500 without a sign-off, whatever the agent tries. It also refuses a second payment or an amount that differs from the decision.
- **The agent cannot sign off.** It has no tool for it.
- **Every step is on record.** Reviewers can see what the agent read, decided and tried to pay.
- **The prompt is visible.** The dashboard shows the exact text the agent works from.

## Run it

You need Python 3.12, [uv](https://docs.astral.sh/uv/), Node 24 or later and an [OpenRouter](https://openrouter.ai) key.

```
uv sync
npm install
```

Copy `.env.example` to `.env` and add your key. Then:

- `npm run dev` starts the API and the dashboard at http://localhost:5173
- `uv run -m agent` works every waiting claim, or `uv run -m agent C-103` works one
- `npm run reset` puts every claim back in the queue

## Tests

`npx playwright install chromium` once, then `npm run check`. It runs linting, type checks, unit tests and browser tests. No test calls a model.

## Limits

- This is a prototype. It has no sign-in, and payments are only recorded.
- The model works out each payout, so results can vary between runs. A next step is to calculate payouts in code.

Fernway, its customers and its policy terms are fictional.
