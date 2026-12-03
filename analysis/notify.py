"""Send messages to the owner through ntfy. The only sender in this repository.

Topics come from the environment (`NTFY_TOPIC`, `NTFY_REPLY_TOPIC`). Their values
are never logged, printed or written into the repository.

Plain-language rules for every message:
- Title: what happened, in ordinary words (never a bare ref or a variable name).
- Body line 1: what it means for us.
- Last content line before an optional ``[ref]``: ``You need to: nothing`` or
  ``You need to: <one action>``.
- Times as ``12:46 PM Central``. Refs only at the very end, in brackets.
- Loud priority only when ``You need to`` is not ``nothing``.

    needs_you(title, body, action_id)  — for a yes/no (buttons) or a loud non-yes/no ask
    result(title, body)                — outcomes; need is nothing; default priority
    daily(body)                        — morning brief; low priority
"""
from __future__ import annotations

import os
import re
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

NTFY_HOST = os.environ.get("NTFY_HOST", "https://ntfy.sh").rstrip("/")
CENTRAL = ZoneInfo("America/Chicago")
_NEED = re.compile(r"^You need to:\s*(.+)$", re.MULTILINE)


def _require_topic() -> str:
    topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    if not topic:
        raise SystemExit("NTFY_TOPIC is not set")
    return topic


def _reply_topic() -> str:
    topic = (os.environ.get("NTFY_REPLY_TOPIC") or "").strip()
    if not topic:
        raise SystemExit("NTFY_REPLY_TOPIC is not set")
    return topic


def _token() -> str:
    """NTFY_TOKEN: an access token for topics that need one to read and post (#176). Never logged or printed."""
    return (os.environ.get("NTFY_TOKEN") or "").strip()


def auth_headers() -> dict:
    token = _token()
    return {"Authorization": f"Bearer {token}"} if token else {}


def central_time(when: datetime) -> str:
    """Format a moment for the owner: ``12:46 PM Central``."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    local = when.astimezone(CENTRAL)
    return local.strftime("%I:%M %p Central").lstrip("0")


def plain_body(meaning: str, *, need: str = "nothing", detail: str = "", ref: str = "") -> str:
    """Build a body: meaning, optional detail, You need to, optional [ref] last."""
    lines = [meaning.strip()]
    if detail.strip():
        lines.append(detail.strip())
    need_text = (need or "nothing").strip() or "nothing"
    lines.append(f"You need to: {need_text}")
    if ref.strip():
        lines.append(f"[{ref.strip()}]")
    return "\n".join(lines)


def need_from_body(body: str) -> str:
    match = _NEED.search(body or "")
    if not match:
        return "nothing"
    return match.group(1).strip() or "nothing"


def _post(title: str, body: str, priority: str, actions: str = "") -> None:
    topic = _require_topic()
    headers = {
        "Title": title,
        "Priority": priority,
        "Tags": "memo",
    }
    headers.update(auth_headers())
    if actions:
        headers["Actions"] = actions
    request = urllib.request.Request(
        f"{NTFY_HOST}/{topic}",
        data=body.encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()


def needs_you(title: str, body: str, action_id: str) -> None:
    """Ask the owner. Loud because ``You need to`` is not nothing.

    With an action_id: Yes/No buttons that POST ``<action_id> yes|no`` to the
    reply topic. With an empty action_id: loud, no buttons (not a yes/no action).
    """
    if need_from_body(body) == "nothing":
        raise ValueError("needs_you requires You need to: <action>, not nothing")
    action_id = (action_id or "").strip()
    if not action_id:
        _post(title, body, priority="urgent", actions="")
        return
    reply = _reply_topic()
    token = _token()
    if token:
        # access-controlled topics: only someone holding the token can read this, so the one-tap Yes is the owner's
        auth = f", headers.Authorization=Bearer {token}"
        actions = (
            f"http, Yes, {NTFY_HOST}/{reply}, method=POST, body='{action_id} yes'{auth}, clear=true; "
            f"http, No, {NTFY_HOST}/{reply}, method=POST, body='{action_id} no'{auth}, clear=true"
        )
    else:
        # public topics (#176): a Yes button anyone reading the topic could press is never sent; a yes needs the
        # owner's PIN, which no notification carries
        actions = f"http, No, {NTFY_HOST}/{reply}, method=POST, body='{action_id} no', clear=true"
        body = body.rstrip() + f"\nTo approve, reply on your reply topic: {action_id} yes <your PIN>"
    _post(title, body, priority="high", actions=actions)


def result(title: str, body: str) -> None:
    """Report an outcome. Need must be nothing; default priority (not loud)."""
    if need_from_body(body) != "nothing":
        raise ValueError("result() is for You need to: nothing; use needs_you for an action")
    _post(title, body, priority="default", actions="")


def daily(body: str) -> None:
    """Morning brief at low priority. Appends You need to: nothing when missing."""
    if "You need to:" not in body:
        body = body.rstrip() + "\nYou need to: nothing"
    _post("Morning update", body, priority="low", actions="")
