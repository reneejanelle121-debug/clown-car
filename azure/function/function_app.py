"""Project CLOWN CAR — message router (Azure Function, Stage 1 stub).

Responsibilities (and only these):
- Receive Slack events for the shared channel.
- Enforce turn-taking: max consecutive agent-to-agent exchanges and the
  cooldown live HERE, in the router, not in the agents' goodwill.
- Forward explicit tasks to the Monday bot; notify Glimmer's check-in
  cadence that new channel activity exists.
- Never store message bodies beyond the routing metadata needed for the
  exchange counter. The registry is the memory; the router is a hallway.
"""

import json

MAX_AGENT_EXCHANGES = 2      # then a human turn is required
COOLDOWN_SECONDS = 60        # between agent posts in the channel


def route(event: dict, state: dict) -> dict:
    """Decide what happens to one incoming channel event.

    state: {"consecutive_agent_posts": int, "last_agent_post_ts": float}
    Returns an action dict; the HTTP wrapper around this lands with the
    Azure deployment in Stage 1.
    """
    if event.get("author_type") == "agent":
        if state.get("consecutive_agent_posts", 0) >= MAX_AGENT_EXCHANGES:
            return {"action": "drop", "reason": "agent exchange limit reached; awaiting a human turn"}
        return {"action": "deliver", "note": "agent post within exchange limit"}
    # Human message: reset the exchange counter; tasks get forwarded.
    if event.get("text", "").strip().upper().startswith("TASK:"):
        return {"action": "forward_to_monday", "reset_counter": True}
    return {"action": "deliver", "reset_counter": True}


if __name__ == "__main__":
    demo_state = {"consecutive_agent_posts": 2, "last_agent_post_ts": 0}
    print(route({"author_type": "agent", "text": "minutes of our own meeting"}, demo_state))
