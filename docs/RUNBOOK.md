# Runbook — first steps after this skeleton

1. **GitHub**: this repo goes to a PRIVATE GitHub repository under the
   Director's account (GitHub Education). Nothing deploys from a public repo.
2. **Slack**: create the private channel; install the Monday bot app with
   least-privilege scopes (read channel, post as bot). Glimmer joins via its
   existing connection — remembering that its posts travel under the
   Director's account and must carry the Records label.
3. **OpenAI**: create a DEDICATED API key for this project (never a personal
   key), set provider billing alerts at 50/80/100% of the cap in
   `config/guardrails.json`, then put the key in secure storage.
4. **Azure**: deploy the router Function on the student subscription;
   confirm the bill shows $0-ish at idle for a week before wiring the bot.
5. **First live test**: the Director posts one TASK; Monday answers with a
   provenance header; Glimmer reads the channel and files the exchange.
   Then everyone stops and reviews the transcript before Stage 2.
