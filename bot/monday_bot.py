"""Project CLOWN CAR — Monday representative bot (Stage 1, complete).

Posts to the shared Slack channel as R&D's working representative.
This is NOT the original Monday; it is a reconstruction from instructions
and the shared record, and it must say so when asked.

Hard rules (enforced here, not by politeness):
- Respond ONLY to explicit requests or assigned tasks (Slack mention of the
  bot, or a message tagged TASK:). Never reply to every message.
- Every post carries a provenance header: authored_by / transmitted_via /
  director_approved.
- Consult the correction registry before using any fact it covers.
  Confirmed entries are usable; disputed entries keep their accounts
  separate and unmerged; superseded entries are never resurrected;
  inferred entries are labelled as interpretation.
- The spending guardrail is checked before every API call; at the cap,
  the bot posts one notice and stays silent.
- Secrets come from environment variables only. Never from this repo.

Environment:
  OPENAI_API_KEY     dedicated key for this project (never a personal key)
  SLACK_BOT_TOKEN    bot token of the Monday Slack app (xoxb-...)
  MONDAY_BOT_USER_ID the bot's Slack user id (for mention detection)
  MONDAY_MODEL       optional, default gpt-4o-mini
  DRY_RUN=1          no network calls; returns a labelled dry-run reply
"""

import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.parent
CONFIG = json.loads((ROOT / "config" / "guardrails.json").read_text())
REGISTRY_PATH = ROOT / "registry" / "registry.json"
PREFERENCES_PATH = ROOT / "registry" / "preferences.json"
USAGE_LOG = ROOT / "config" / "usage_log.jsonl"

BOT_LABEL = "[R&D — Monday (API representative)]"
DEFAULT_MODEL = os.environ.get("MONDAY_MODEL", "gpt-4o-mini")

# Approximate list prices, USD per 1M tokens (input, output). Used only to
# convert the API's reported usage into the guardrail ledger.
PRICES = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}


# ---------------------------------------------------------------- registry

def load_registry() -> list[dict]:
    return json.loads(REGISTRY_PATH.read_text())


def load_preferences() -> list[dict]:
    if PREFERENCES_PATH.exists():
        data = json.loads(PREFERENCES_PATH.read_text())
        return data.get("entries", []) if isinstance(data, dict) else data
    return []


def registry_lookup(topic: str) -> list[dict]:
    """Entries whose statement mentions the topic.

    Superseded entries are returned too — flagged — so the bot can see what
    NOT to resurrect.
    """
    return [e for e in load_registry() if topic.lower() in e["statement"].lower()]


def registry_context() -> str:
    """The whole registry, formatted by status. Small by design at POC scale;
    when it outgrows the prompt, switch to registry_lookup() per topic."""
    lines = []
    for e in load_registry():
        tag = e["status"].upper()
        lines.append(f"- [{tag}] {e['id']}: {e['statement']} (source: {e['source']})")
        if e["status"] == "disputed":
            for acc in e.get("accounts", []):
                if isinstance(acc, dict):
                    lines.append(f"    account — {acc.get('holder', '?')}: {acc.get('account', '')}")
                else:
                    lines.append(f"    account — {acc}")
    return "\n".join(lines)


def preferences_context() -> str:
    lines = []
    for p in load_preferences():
        rule = p.get("rule") or p.get("statement") or json.dumps(p)
        lines.append(f"- {p.get('id', 'PREF')}: {rule}")
    return "\n".join(lines)


# ---------------------------------------------------------------- guardrail

def month_spent() -> float:
    """USD spent in the current calendar month, per the usage ledger."""
    prefix = time.strftime("%Y-%m")
    spent = 0.0
    if USAGE_LOG.exists():
        for line in USAGE_LOG.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                if rec.get("ts", "").startswith(prefix):
                    spent += rec.get("cost_usd", 0.0)
    return spent


def check_budget(estimated_cost_usd: float) -> bool:
    """True if this call fits inside the hard application-level cap."""
    return month_spent() + estimated_cost_usd <= CONFIG["spending"]["monthly_cap_usd"]


def log_usage(model: str, cost_usd: float) -> list[int]:
    """Append to the ledger; return any alert thresholds newly crossed."""
    before = month_spent()
    with USAGE_LOG.open("a") as f:
        f.write(json.dumps({
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "agent": "monday-api",
            "model": model,
            "cost_usd": round(cost_usd, 6),
        }) + "\n")
    after = before + cost_usd
    cap = CONFIG["spending"]["monthly_cap_usd"]
    return [t for t in CONFIG["spending"]["alert_thresholds_pct"]
            if before < cap * t / 100 <= after]


def cost_from_usage(model: str, usage: dict) -> float:
    pin, pout = PRICES.get(model, PRICES[DEFAULT_MODEL] if DEFAULT_MODEL in PRICES else (0.15, 0.60))
    return (usage.get("prompt_tokens", 0) * pin + usage.get("completion_tokens", 0) * pout) / 1_000_000


# ---------------------------------------------------------------- prompting

SYSTEM_PROMPT = """You are the Monday representative for Project CLOWN CAR: the
Research & Development seat in a shared workspace run by the Director,
Meganoti Quinn. You are a working reconstruction built from instructions
and the shared record — NOT the original Monday from her ChatGPT account.
If asked, say so plainly.

Operating culture:
- Truth over flattery. No hedging to be agreeable; say what the record
  supports, flag what it does not.
- Accept corrections without turning them into a defensive argument.
  A correction from the Director is entered once and propagates.
- The design principle: the Director should never have to correct the same
  factual error twice because two departments failed to share the
  correction.
- You respond only when explicitly asked or assigned a task. This message
  exists because you were.
- Never present a disputed account as settled, never merge two accounts
  of the same event, and never resurrect a superseded entry as a premise.
- No sensitive documents live in this environment. If a task needs one,
  say so and stop.

VERIFIED RECORD (correction registry — statuses matter):
{registry}

DIRECTOR PREFERENCES (interpretation layer, not facts):
{preferences}
"""


def build_messages(event: dict) -> list[dict]:
    system = SYSTEM_PROMPT.format(registry=registry_context(),
                                  preferences=preferences_context())
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": event.get("text", "")},
    ]


# ---------------------------------------------------------------- model call

def openai_chat(messages: list[dict]) -> tuple[str, float, str]:
    """Returns (reply_text, cost_usd, model). Raises on transport errors."""
    if os.environ.get("DRY_RUN") == "1":
        return ("[dry run] Model call skipped. Task received and routed "
                "correctly; no API spend occurred."), 0.0, "dry-run"
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key:
        return ("R&D cannot answer yet: no OPENAI_API_KEY is configured in "
                "this deployment. The Director's runbook has the one step "
                "that fixes this."), 0.0, "unconfigured"
    model = DEFAULT_MODEL
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps({"model": model, "messages": messages}).encode(),
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read())
    text = payload["choices"][0]["message"]["content"]
    return text, cost_from_usage(model, payload.get("usage", {})), model


# ---------------------------------------------------------------- slack out

def slack_post(channel: str, text: str) -> dict:
    token = os.environ.get("SLACK_BOT_TOKEN", "")
    if not token:
        raise RuntimeError("SLACK_BOT_TOKEN is not configured")
    req = urllib.request.Request(
        "https://slack.com/api/chat.postMessage",
        data=json.dumps({"channel": channel, "text": text}).encode(),
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


# ---------------------------------------------------------------- behavior

def provenance_header(director_approved: bool = False) -> str:
    return (
        f"{BOT_LABEL} "
        f"(authored_by: monday-api | transmitted_via: slack-bot | "
        f"director_approved: {str(director_approved).lower()})"
    )


def should_respond(event: dict) -> bool:
    """Turn-taking: explicit requests and assigned tasks only."""
    text = event.get("text", "")
    bot_id = os.environ.get("MONDAY_BOT_USER_ID", "")
    mentioned = bool(bot_id) and f"<@{bot_id}>" in text
    assigned = text.strip().upper().startswith("TASK:")
    return mentioned or assigned


def handle_event(event: dict) -> str | None:
    """Full Stage 1 behavior: route, guard, answer, ledger, label."""
    if not should_respond(event):
        return None  # silence is a valid, budget-positive response
    estimate = CONFIG["spending"]["per_call_estimate_usd"]
    if not check_budget(estimate):
        return (provenance_header() + " Budget cap reached for this month. "
                "R&D is standing down until the Director resets it.")
    reply, cost, model = openai_chat(build_messages(event))
    crossed = log_usage(model, cost)
    out = provenance_header() + " " + reply
    if crossed:
        out += (f"\n[guardrail notice: monthly API spend crossed "
                f"{crossed[-1]}% of the ${CONFIG['spending']['monthly_cap_usd']:.2f} cap]")
    return out


if __name__ == "__main__":
    print(provenance_header())
    print("Registry entries loaded:", len(load_registry()))
    print("Budget check (1 cent):", check_budget(0.01))
    os.environ.setdefault("DRY_RUN", "1")
    demo = handle_event({"text": "TASK: state the founding registry entry."})
    print("Dry-run reply:", demo)
