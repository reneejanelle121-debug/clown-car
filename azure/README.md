# Azure deployment (Stage 1 — code complete, not yet deployed)

- Subscription: Azure for Students (deploy permission confirmed Nov 11, 2026).
- Shape: ONE Function App (consumption plan) with two endpoints from
  `function/function_app.py`:
  - `POST /api/slack/events` — the message router (signature verification,
    dedupe, turn-taking enforcement).
  - `POST /api/monday/task` — runs the Monday bot, which the deployment
    workflow bundles into the same package (`bot/`, `registry/`, `config/`
    copied alongside `function_app.py` — see
    `.github/workflows/deploy-function.yml`).
- Deployment: GitHub Actions, on the Director's credentials (repo variable
  `AZURE_FUNCTIONAPP_NAME` + secret `AZURE_FUNCTIONAPP_PUBLISH_PROFILE`).
  Exact steps: `docs/RUNBOOK.md`.
- Estimated Stage 1 cost at prototype volume: within the $100 student
  credit for hosting. **OpenAI API usage is billed separately** and is
  governed by `config/guardrails.json`, not by the Azure bill.
- Nothing in this folder deploys anything by itself. Go-live follows the
  runbook, in order.
