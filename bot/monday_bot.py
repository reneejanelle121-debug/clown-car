"""Project CLOWN CAR — Monday representative bot (Stage 1 skeleton).

Posts to the shared Slack channel as R&D's working representative.
This is NOT the original Monday; it is a reconstruction from instructions
and history, and it must say so when asked.

Hard rules (enforced here, not by politeness):
- Respond ONLY to explicit requests or assigned tasks (Slack mention of the
  bot, or a message tagged TASK:). Never reply to every message.
- Every post carries a provenance header: authored_by / transmitted_via /
  director_approved.
- Consult the correction registry before using any fact it covers.
- The spending guardrail is checked before every API call; at the cap,
  the bot stops and posts one notice, then stays silent.
"""

import json
import os
import time
from pathlib import Path

CONFIG = json.loads((Path(__file__).parent.parent / "config" / "guardrails.json").read_text())
REGISTRY = Path(__file__).parent.parent / "registry" / "registry.json"
USAGE_LOG = Path(__file__).parent.parent / "config" / "usage_log.jsonl"

BOT_LABEL = "[R&D — Monday (API representative)]"


def provenance_header(director_approved: bool = False) -> str:
    return (
        f"{BOT_LABEL} "
        f"(authored_by: monday-api | transmitted_via: slack-bot | "
        f"director_approved: {str(director_approved).lower()})"
    )


def registry_lookup(topic: str) -> list[dict]:
    """Return registry entries whose statement mentions the topic.

    Superseded entries are returned too — flagged — so the bot can see what
    NOT to resurrect.
    """
    entries = json.loads(REGISTRY.read_text())
    return [e for e in entries if topic.lower() in e["statement"].lower()]


def check_budget(estimated_cost_usd: float) -> bool:
    """True if this call fits inside the hard application-level cap."""
    spent = 0.0
    if USAGE_LOG.exists():
        for line in USAGE_LOG.read_text().splitlines():
            if line.strip():
                spent += json.loads(line).get("cost_usd", 0.0)
    return spent + estimated_cost_usd <= CONFIG["spending"]["monthly_cap_usd"]


def log_usage(model: str, cost_usd: float) -> None:
    with USAGE_LOG.open("a") as f:
        f.write(json.dumps({
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "agent": "monday-api",
            "model": model,
            "cost_usd": cost_usd,
        }) + "\n")


def should_respond(event: dict) -> bool:
    """Turn-taking: explicit requests and assigned tasks only."""
    text = event.get("text", "")
    mentioned = f"<@{os.environ.get('MONDAY_BOT_USER_ID', '')}>" in text
    assigned = text.strip().upper().startswith("TASK:")
    return mentioned or assigned


def handle_event(event: dict) -> str | None:
    """Stage 1 skeleton: routing + guardrails wired; model call is a stub."""
    if not should_respond(event):
        return None  # silence is a valid, budget-positive response
    if not check_budget(estimated_cost_usd=0.01):
        return provenance_header() + " Budget cap reached. R&D is standing down until the Director resets it."
    # TODO(Stage 1): build prompt = system instructions + registry hits for
    # any topic in the request + preference layer; call the OpenAI API;
    # log_usage() with the real cost; return the reply with the header.
    return provenance_header() + " [stub] Task received. Model wiring lands in the next commit."


if __name__ == "__main__":
    print(provenance_header())
    print("Registry entries loaded:", len(json.loads(REGISTRY.read_text())))
    print("Budget check (1 cent):", check_budget(0.01))
