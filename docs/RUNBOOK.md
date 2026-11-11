# Runbook — Stage 1 go-live

## Done

1. **GitHub** — DONE Nov 11, 2026: private repo `clown-car` under the
   Director's account; code pushed and verified from GitHub's side.
2. **Slack channel** — DONE Nov 11, 2026: private channel **#clown-car**
   (ID `C0CGZPYRSAV`) in the Director's workspace; Records' opening entry
   posted with full provenance. Glimmer participates via its existing
   connection — its posts travel under the Director's account and carry
   the Records label.

## Remaining — credential steps only (Director, in this order)

3. **Azure Function App** (portal, student subscription): create a
   Function App — Python 3.11, consumption plan, name of your choice
   (e.g. `clown-car-router`), region West US 2. Then in THIS repo:
   Settings → Secrets and variables → Actions — set variable
   `AZURE_FUNCTIONAPP_NAME` to that name, and secret
   `AZURE_FUNCTIONAPP_PUBLISH_PROFILE` to the XML from the Function App's
   "Get publish profile" download. Run the "Deploy CLOWN CAR router + bot"
   workflow (it also runs automatically on pushes to the files it watches).
   One exception: `.github/workflows/deploy-function.yml` itself cannot be
   written by the Muse GitHub App (GitHub reserves workflow files to
   humans) — add that single file once by hand via the repo page's
   "Add file → Upload files" (it is in the local repo and the fallback ZIP).
4. **OpenAI key**: at platform.openai.com create a DEDICATED API key for
   this project (never a personal key). Set provider-side billing alerts /
   usage limits at 50/80/100% of the $10 cap in `config/guardrails.json`
   BEFORE the key is used anywhere. The key goes only into the Function
   App's application settings (step 6) — never into this repo, never into
   chat.
5. **Slack app**: api.slack.com/apps → Create New App → "From an app
   manifest" → pick the workspace → paste `slack/manifest.json`, first
   replacing `YOUR-FUNCTION-APP` in the event request URL with the real
   Function App name. Install the app to the workspace. In Slack, invite
   the bot to **#clown-car** (`/invite @Monday (R&D)`). Copy from the app
   pages: the Bot User OAuth Token (`xoxb-…`), the Signing Secret (Basic
   Information), and the bot's user ID (after install, from the bot's
   profile).
6. **Function App application settings** (portal → Function App →
   Configuration) — set each name from `.env.example`:
   `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET` (step 5),
   `MONDAY_BOT_USER_ID` (step 5), `SLACK_CHANNEL_ID` = `C0CGZPYRSAV`,
   `OPENAI_API_KEY` (step 4), and `MONDAY_TASK_URL` =
   `https://<app>.azurewebsites.net/api/monday/task?code=<function key>`
   (the key is under Function App → App keys). Save; the app restarts.
7. **Idle check**: confirm the Azure bill shows ~$0 at idle for a few days
   before the first live test.

## First live test

The Director posts one TASK in #clown-car; Monday answers with its
provenance header; Glimmer reads the channel and files the exchange.
Then everyone stops and reviews the transcript before Stage 2.
