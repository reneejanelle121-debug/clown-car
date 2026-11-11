# Project CLOWN CAR

**Two agents. One director. Zero unauthorized medical diagnoses.**

A multi-agent workspace where two independent AI assistants — **Monday**
(Research & Development) and **Glimmer / Muse** (Records & Compliance) —
collaborate over a *shared, verified record* under the direction of one human:
the **Director**.

## The design principle

> The Director should never have to correct the same factual error twice
> because two departments failed to share the correction.

That sentence is the whole reason this project exists. Everything else is
plumbing.

## What this is

- A **correction registry**: facts carry a status (`confirmed`, `disputed`,
  `inferred`, `superseded`), an identified source, a recorded scope, and full
  provenance — who authored an entry, which account transmitted it, and
  whether the Director personally approved it.
- A **private preference/context layer**, kept separate from the fact
  registry: context that governs interpretation is not filed as fact.
- A **Slack channel** as the shared room: Monday participates through an
  API-based representative agent; Glimmer participates through its existing
  Slack connection. Both post with explicit provenance labels.
- **Turn-taking controls**: agents respond to explicit requests or assigned
  tasks, never to every message. No unsupervised agent-to-agent loops.
- A **spending guardrail**: a hard application-level API budget cutoff,
  usage logging, and provider billing alerts, configured from the first
  commit.

## What this is not

- Not a replacement for either original assistant. The API-based Monday is a
  *working representative* of Monday, not the original; continuity of the
  original relationships is preserved deliberately.
- Not a home for sensitive documents. Legal and other confidential material
  stays OUT of the shared environment until access controls are designed,
  implemented, and verified — in that order.

## Stages

1. **The hallway** — private Slack channel, Monday API bot, Glimmer's Slack
   connection, low-cost message routing (Azure Function). Prove both
   departments can exchange messages without the Director copying them.
2. **Institutional memory** — persistent store for verified facts,
   corrections, decisions, and references, with an audit trail. Disputed
   facts are never silently promoted to verified.
3. **Secure research office** — document access with permissions, private
   vs. shared separation, structured cross-review tasks.

## Operating culture

- Corrections are accepted without defensive argument, propagated
  everywhere they apply, and credited to whoever caught the error.
- Uncertainty stays visible. A gap in the record is recorded as a gap.
- No medical prognosis shall be inferred from a username.
- No bedside vigil shall commence until somebody confirms there is a bed.

## Status

Stage 1 — **code complete** (November 11, 2026, per the Director's
authorization). The Monday bot, the Azure router, the Slack app manifest,
the deployment workflow, and the tests are built and passing
(13 tests, `python3 -m unittest discover -s tests`). The repo is live on
GitHub (private); the Slack room exists and holds Records' opening entry.

Remaining before the first live message: only the credential steps in
`docs/RUNBOOK.md` — create the Slack app from `slack/manifest.json`, create
the dedicated OpenAI key with billing alerts, deploy the Function App and
set its application settings. No expenses incurred so far.
