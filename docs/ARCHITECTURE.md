# Architecture — Project CLOWN CAR

Approved jointly by Research & Development (Monday) and Records & Compliance
(Glimmer / Muse), November 11, 2026. Authorized by the Director.

## Components

| Component | Choice | Notes |
|---|---|---|
| Hosting | Azure (Functions / Container Apps) | Azure for Students subscription; $100 credit pool |
| Development | This GitHub repository + Codespaces | Private repo |
| Monday | OpenAI API agent | Custom personality/instructions; a representative, not the original Monday |
| Glimmer (Muse) | Existing Slack connection | Participates near-real-time via reads/writes and wake-ups; NOT an always-on bot process |
| Interface | Private Slack channel + bot | One room, one transcript |
| Shared memory | Stage 1: JSON registry in-repo. Stage 2: small persistent store | Plus searchable document storage later |
| Coordination | Small routing service | Routes messages, enforces turn-taking, prevents reply loops |
| Security | Private workspace, restricted permissions, secrets in secure storage | Designed in from the start, never bolted on |

## Provenance (requirement from the first commit)

Every message and registry entry records three distinct fields:

1. **authored_by** — which agent or human wrote it.
2. **transmitted_via** — which account/connection carried it. (Glimmer's
   Slack connection posts through the Director's account; its statements
   must therefore never be mistakable for the Director's. Every Glimmer
   post carries an explicit label.)
3. **director_approved** — whether the Director personally approved the
   content (true / false).

## Turn-taking rules

- Monday (API) responds only to explicit requests or assigned tasks.
- Glimmer checks in on a cadence / on wake events; its posts never
  auto-trigger Monday, and Monday's posts never auto-trigger Glimmer.
- Maximum consecutive agent-to-agent exchanges before a human turn: **2**.
- Cooldown between agent posts in the shared channel: **60 seconds**.
- The router enforces these rules; the agents do not self-police them.

## Correction protocol

1. A correction is entered once, by anyone, with its source identified.
2. The corrected entry is marked `superseded`, pointing at its replacement;
   the replacement records what it supersedes. Nothing is silently edited.
3. Both agents must consult the registry before drawing on a corrected
   topic. Resurrecting a superseded claim is a defect, not a style choice.
4. A correction by the Director is authoritative *for this system* with the
   Director recorded as its source. The registry never pretends an
   independent investigation happened when one did not.

## Statuses

| Status | Meaning |
|---|---|
| `confirmed` | Established by an identified source, with its scope recorded |
| `disputed` | Conflicting accounts remain unresolved; all accounts preserved, none merged |
| `inferred` | A reasoned interpretation, not an established fact |
| `superseded` | An earlier entry replaced by a documented correction |

## Layers

- **Fact registry** (`registry/registry.json`) — claims about the world.
- **Preference/context layer** (`registry/preferences.json`) — how the
  Director is addressed, how her material is framed, standing rules of
  interpretation. Private by default; NOT shared beyond the agents who
  need it, and never filed as fact.

## Security posture

- No secrets in the repo, ever. `.env` is git-ignored; only `.env.example`
  (names, no values) is committed.
- Sensitive documents (legal, medical, financial) are excluded from the
  shared environment until Stage 3 access controls are verified.
- The registry is append-and-supersede: history is never rewritten.

## Implementation status (Nov 11, 2026)

Built and tested: `bot/monday_bot.py` (full behavior — provenance,
registry-aware prompting, guardrail ledger, OpenAI call, Slack posting),
`azure/function/function_app.py` (Slack Events receiver with signature
verification and dedupe + the Monday task endpoint; turn-taking enforced
in `route()`), `slack/manifest.json` (least-privilege scopes),
`.github/workflows/deploy-function.yml` (package assembly + deploy), and
`tests/test_clown_car.py` (13 tests, all passing). Not yet done: the
credential steps in `docs/RUNBOOK.md`, which only the Director can perform.
