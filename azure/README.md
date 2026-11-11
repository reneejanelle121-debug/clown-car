# Azure deployment (Stage 1 — not yet deployed)

- Subscription: Azure for Students (deploy permission confirmed Nov 11, 2026).
- Shape: one Function App (consumption plan) running `function/function_app.py`
  as the message router; the Monday bot runs as a small Container App or a
  second function behind the router.
- Estimated Stage 1 cost at prototype volume: within the $100 student credit
  for hosting. **OpenAI API usage is billed separately** and is governed by
  `config/guardrails.json`, not by the Azure bill.
- Nothing in this folder deploys anything by itself. Deployment is a
  separate, Director-approved step.
