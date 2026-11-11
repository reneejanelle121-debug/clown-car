"""Project CLOWN CAR — message router + Monday endpoint (Azure Functions).

Two HTTP endpoints:
  POST /api/slack/events   Slack Events API receiver for the shared channel.
  POST /api/monday/task    Internal: the forwarded-task endpoint. Runs the
                           Monday bot (bundled into the deployment package
                           by the GitHub Actions workflow) and posts its
                           reply to the channel as the Monday Slack app.

Router responsibilities (and only these):
- Verify Slack request signatures; answer url_verification challenges;
  dedupe retried events.
- Enforce turn-taking HERE, not in the agents' goodwill: max consecutive
  agent-to-agent exchanges, then a human turn is required; a cooldown
  between agent posts.
- Forward explicit tasks (TASK: prefix or a mention of the Monday bot)
  from human messages to the Monday endpoint.
- Never store message bodies beyond routing metadata. The registry is the
  memory; the router is a hallway.

State note: the exchange counter lives in module memory. On a consumption
plan that is best-effort (instances recycle), which is acceptable for a
Stage 1 proof of concept; Stage 2 moves it to the persistent store.

Environment:
  SLACK_SIGNING_SECRET   from the Monday Slack app's Basic Information page
  MONDAY_BOT_USER_ID     the Monday bot's Slack user id
  MONDAY_TASK_URL        this app's own /api/monday/task URL
  (plus the bot's own OPENAI_API_KEY / SLACK_BOT_TOKEN — see monday_bot.py)
"""

import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import azure.functions as func
except ImportError:  # local test runs without the Functions runtime
    func = None

MAX_AGENT_EXCHANGES = 2      # then a human turn is required
COOLDOWN_SECONDS = 60        # between agent posts in the channel

_state = {"consecutive_agent_posts": 0, "last_agent_post_ts": 0.0}
_seen_event_ids: set[str] = set()

AGENT_USER_IDS = {uid for uid in [os.environ.get("MONDAY_BOT_USER_ID", "")] if uid}

# Records posts travel through the Director's own Slack identity, so a
# user-id check cannot recognise them — and must not: the Director's own
# messages are human turns. Agent posts are recognised by their mandatory
# provenance labels instead.
AGENT_LABEL_PREFIXES = ("[R&D", "[Records & Compliance")


# ------------------------------------------------------------------- rules

def route(event: dict, state: dict, now: float | None = None) -> dict:
    """Decide what happens to one incoming channel event.

    event: {"author_type": "agent"|"human", "text": str, ...}
    state: {"consecutive_agent_posts": int, "last_agent_post_ts": float}
    """
    now = time.time() if now is None else now
    if event.get("author_type") == "agent":
        if state.get("consecutive_agent_posts", 0) >= MAX_AGENT_EXCHANGES:
            return {"action": "drop", "reason": "agent exchange limit reached; awaiting a human turn"}
        if now - state.get("last_agent_post_ts", 0.0) < COOLDOWN_SECONDS:
            return {"action": "drop", "reason": "agent cooldown in effect"}
        return {"action": "deliver", "note": "agent post within exchange limit"}
    # Human message: reset the exchange counter; tasks get forwarded.
    if event.get("text", "").strip().upper().startswith("TASK:"):
        return {"action": "forward_to_monday", "reset_counter": True}
    bot_id = os.environ.get("MONDAY_BOT_USER_ID", "")
    if bot_id and f"<@{bot_id}>" in event.get("text", ""):
        return {"action": "forward_to_monday", "reset_counter": True}
    return {"action": "deliver", "reset_counter": True}


def verify_slack_signature(signing_secret: str, timestamp: str,
                           body: bytes, signature: str) -> bool:
    """Slack v0 signature check, with the standard 5-minute tolerance."""
    if not signing_secret or not timestamp or not signature:
        return False
    if abs(time.time() - int(timestamp)) > 60 * 5:
        return False
    base = b"v0:" + timestamp.encode() + b":" + body
    expected = "v0=" + hmac.new(signing_secret.encode(), base,
                                hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def classify(payload_event: dict) -> dict:
    user = payload_event.get("user", "")
    text = payload_event.get("text", "")
    is_agent = (bool(payload_event.get("bot_id")) or user in AGENT_USER_IDS
                or text.startswith(AGENT_LABEL_PREFIXES))
    return {
        "author_type": "agent" if is_agent else "human",
        "text": payload_event.get("text", ""),
        "user": user,
        "channel": payload_event.get("channel", ""),
        "ts": payload_event.get("ts", ""),
    }


def forward_to_monday(event: dict) -> None:
    url = os.environ.get("MONDAY_TASK_URL", "")
    if not url:
        return
    req = urllib.request.Request(
        url, data=json.dumps(event).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=25)
    except Exception:
        pass  # routing must never fail the Slack ack; the log keeps the trace


# ------------------------------------------------------------------- app

if func is not None:
    app = func.FunctionApp()

    @app.route(route="slack/events", methods=["POST"], auth_level=func.AuthLevel.ANONYMOUS)
    def slack_events(req: func.HttpRequest) -> func.HttpResponse:
        body = req.get_body()
        if not verify_slack_signature(
                os.environ.get("SLACK_SIGNING_SECRET", ""),
                req.headers.get("X-Slack-Request-Timestamp", ""),
                body,
                req.headers.get("X-Slack-Signature", "")):
            return func.HttpResponse("bad signature", status_code=401)
        payload = json.loads(body)
        if payload.get("type") == "url_verification":
            return func.HttpResponse(json.dumps({"challenge": payload["challenge"]}),
                                     mimetype="application/json")
        if payload.get("type") == "event_callback":
            event_id = payload.get("event_id", "")
            if event_id in _seen_event_ids:
                return func.HttpResponse("dup", status_code=200)
            _seen_event_ids.add(event_id)
            event = classify(payload.get("event", {}))
            decision = route(event, _state)
            if decision.get("reset_counter"):
                _state["consecutive_agent_posts"] = 0
            if decision["action"] == "deliver" and event["author_type"] == "agent":
                _state["consecutive_agent_posts"] += 1
                _state["last_agent_post_ts"] = time.time()
            elif decision["action"] == "forward_to_monday":
                forward_to_monday(event)
        return func.HttpResponse("ok", status_code=200)

    @app.route(route="monday/task", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
    def monday_task(req: func.HttpRequest) -> func.HttpResponse:
        from bot.monday_bot import handle_event, slack_post
        event = req.get_json()
        reply = handle_event(event)
        if reply is None:
            return func.HttpResponse("no response warranted", status_code=200)
        channel = event.get("channel") or os.environ.get("SLACK_CHANNEL_ID", "")
        result = slack_post(channel, reply)
        _state["consecutive_agent_posts"] += 1
        _state["last_agent_post_ts"] = time.time()
        return func.HttpResponse(json.dumps(result), mimetype="application/json")


if __name__ == "__main__":
    demo_state = {"consecutive_agent_posts": 2, "last_agent_post_ts": 0}
    print(route({"author_type": "agent", "text": "minutes of our own meeting"},
                demo_state, now=10_000.0))
    print(route({"author_type": "human", "text": "TASK: summarise the registry"},
                {"consecutive_agent_posts": 0, "last_agent_post_ts": 0}, now=10_000.0))
    print(route({"author_type": "agent", "text": "first reply"},
                {"consecutive_agent_posts": 0, "last_agent_post_ts": 0}, now=10_000.0))
    print(route({"author_type": "agent", "text": "too soon"},
                {"consecutive_agent_posts": 1, "last_agent_post_ts": 9_990.0}, now=10_000.0))
