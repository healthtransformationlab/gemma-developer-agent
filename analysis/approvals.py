"""Listen for Yes/No replies on NTFY_REPLY_TOPIC and run one approved command.

An action_id is created when ``ask`` sends a ``needs_you`` message. It names
exactly one command (`gpu:<label>` or `submit:<sha256>`), expires after 12 hours
and works once. Anything else is ignored and logged.

A yes runs only when it is the owner's (#176): either the topics are access-controlled
(`NTFY_TOKEN` set, and the one-tap Yes button carries the token), or the reply carries the
owner's PIN, ``<action_id> yes <APPROVAL_PIN>``, which no notification shows. With neither
configured every yes is refused; a wrong PIN burns the request.

    python analysis/approvals.py          # listen forever
    python analysis/approvals.py --once   # handle one polled batch (tests/services)
"""
from __future__ import annotations

import argparse
import csv
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import notify  # noqa: E402

PENDING_PATH = ROOT / "analysis" / "pending_approvals.json"
LOG_PATH = ROOT / "analysis" / "approval_log.csv"
LOG_COLUMNS = ["action_id", "asked_ts", "answered_ts", "answer", "command"]
TTL = timedelta(hours=12)
TS = "%Y-%m-%dT%H:%M:%SZ"
_GPU = re.compile(r"^gpu:[a-z0-9][a-z0-9-]{0,23}$")
_SUBMIT = re.compile(r"^submit:[0-9a-f]{64}$")
NTFY_HOST = os.environ.get("NTFY_HOST", "https://ntfy.sh").rstrip("/")


def _approval_pin() -> str:
    """APPROVAL_PIN: the owner's PIN for a yes on public topics (#176). Never sent, logged or stored."""
    return (os.environ.get("APPROVAL_PIN") or "").strip()


def _yes_is_authorized(pin: str) -> str:
    """'' when this yes may run; otherwise the log answer saying why not (fail closed)."""
    if notify.auth_headers():
        return ""                      # access-controlled topics: only the token holder could have posted
    expected = _approval_pin()
    if not expected:
        return "ignored:no-auth-configured"
    return "" if pin and hmac.compare_digest(pin, expected) else "ignored:bad-pin"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ts(when: datetime | None = None) -> str:
    return (when or _now()).strftime(TS)


def _parse_ts(text: str) -> datetime:
    return datetime.strptime(text, TS).replace(tzinfo=timezone.utc)


def validate_command(command: str) -> str:
    command = (command or "").strip()
    if _GPU.match(command) or _SUBMIT.match(command):
        return command
    raise ValueError("command must be gpu:<label> (≤24 chars) or submit:<sha256>")


def _load_pending() -> dict:
    if not PENDING_PATH.is_file():
        return {}
    return json.loads(PENDING_PATH.read_text(encoding="utf-8"))


def _save_pending(data: dict) -> None:
    PENDING_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PENDING_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(PENDING_PATH)


def _append_log(row: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    new_file = not LOG_PATH.is_file()
    with LOG_PATH.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_COLUMNS, lineterminator="\n")
        if new_file:
            writer.writeheader()
        writer.writerow({column: row.get(column, "") for column in LOG_COLUMNS})


def ask(title: str, body: str, command: str) -> str:
    """Create an action_id for ``command``, send needs_you, return the id."""
    command = validate_command(command)
    action_id = secrets.token_hex(8)
    pending = _load_pending()
    pending[action_id] = {
        "command": command,
        "asked_ts": _ts(),
        "used": False,
    }
    _save_pending(pending)
    notify.needs_you(title, body, action_id)
    return action_id


def run_command(command: str) -> int:
    """Run an approved GPU label or submit a zip whose SHA-256 matches."""
    command = validate_command(command)
    if command.startswith("gpu:"):
        label = command.split(":", 1)[1]
        script = Path("/home/developer/projects/health-transformation-lab-nlp/kaggle/official_agent_run.py")
        if not script.is_file():
            print(f"official_agent_run.py missing; would run gpu:{label}", file=sys.stderr)
            return 1
        return subprocess.call(
            [sys.executable, str(script), "--batch", "--label", label, "--competition", "gemma-4-developer-agent"],
            cwd=str(script.parent.parent),
        )
    digest = command.split(":", 1)[1]
    # Find a candidate zip under analysis/ or /tmp whose sha256 matches.
    candidates = list((ROOT / "analysis").glob("candidate-*.zip")) + list(Path("/tmp").glob("candidate-*.zip"))
    import hashlib
    for path in candidates:
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if sha == digest:
            return subprocess.call(
                ["kaggle", "competitions", "submit", "-c", "gemma-4-developer-agent",
                 "-f", str(path), "-m", f"approved submit:{digest[:12]}"],
            )
    print(f"no zip matches submit:{digest[:12]}…", file=sys.stderr)
    return 1


def handle_reply(message: str, now: datetime | None = None) -> None:
    """Handle one reply body of the form ``<action_id> yes|no``."""
    now = now or _now()
    text = (message or "").strip()
    parts = text.split()
    if len(parts) not in (2, 3):
        _append_log({
            "action_id": "",
            "asked_ts": "",
            "answered_ts": _ts(now),
            "answer": f"ignored:bad-format",
            "command": "",
        })
        return
    action_id, answer = parts[0], parts[1].lower()
    pin = parts[2] if len(parts) == 3 else ""
    pending = _load_pending()
    row = pending.get(action_id)
    if row is None:
        _append_log({
            "action_id": action_id,
            "asked_ts": "",
            "answered_ts": _ts(now),
            "answer": "ignored:unknown",
            "command": "",
        })
        return
    asked_ts = row.get("asked_ts") or ""
    command = row.get("command") or ""
    if row.get("used"):
        _append_log({
            "action_id": action_id,
            "asked_ts": asked_ts,
            "answered_ts": _ts(now),
            "answer": "ignored:already-used",
            "command": command,
        })
        return
    if asked_ts and now - _parse_ts(asked_ts) > TTL:
        row["used"] = True
        pending[action_id] = row
        _save_pending(pending)
        _append_log({
            "action_id": action_id,
            "asked_ts": asked_ts,
            "answered_ts": _ts(now),
            "answer": "ignored:expired",
            "command": command,
        })
        return
    if answer == "no":
        row["used"] = True
        pending[action_id] = row
        _save_pending(pending)
        _append_log({
            "action_id": action_id,
            "asked_ts": asked_ts,
            "answered_ts": _ts(now),
            "answer": "no",
            "command": command,
        })
        return
    if answer != "yes":
        _append_log({
            "action_id": action_id,
            "asked_ts": asked_ts,
            "answered_ts": _ts(now),
            "answer": f"ignored:{answer}",
            "command": command,
        })
        return
    refused = _yes_is_authorized(pin)
    if refused:
        if refused == "ignored:bad-pin" and pin:
            row["used"] = True          # a wrong PIN burns the request, so the PIN can't be guessed over many tries
            pending[action_id] = row
            _save_pending(pending)
        _append_log({
            "action_id": action_id,
            "asked_ts": asked_ts,
            "answered_ts": _ts(now),
            "answer": refused,
            "command": command,
        })
        return
    row["used"] = True
    pending[action_id] = row
    _save_pending(pending)
    _append_log({
        "action_id": action_id,
        "asked_ts": asked_ts,
        "answered_ts": _ts(now),
        "answer": "yes",
        "command": command,
    })
    run_command(command)


def _reply_topic() -> str:
    topic = (os.environ.get("NTFY_REPLY_TOPIC") or "").strip()
    if not topic:
        raise SystemExit("NTFY_REPLY_TOPIC is not set")
    return topic


def poll_once() -> int:
    """Fetch recent messages on the reply topic and handle each."""
    topic = _reply_topic()
    url = f"{NTFY_HOST}/{topic}/json?poll=1&since=10m"
    request = urllib.request.Request(url, method="GET", headers=notify.auth_headers())
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read().decode("utf-8", errors="replace")
    count = 0
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if payload.get("event") not in (None, "message") and payload.get("message") is None:
            continue
        message = payload.get("message") or ""
        if not message:
            continue
        handle_reply(message)
        count += 1
    return count


def listen_forever(poll_seconds: float = 5.0) -> None:
    """Long-poll the reply topic. Survives transient network errors."""
    topic = _reply_topic()
    url = f"{NTFY_HOST}/{topic}/json"
    while True:
        try:
            request = urllib.request.Request(url, method="GET", headers=notify.auth_headers())
            with urllib.request.urlopen(request, timeout=90) as response:
                while True:
                    line = response.readline()
                    if not line:
                        break
                    try:
                        payload = json.loads(line.decode("utf-8", errors="replace"))
                    except json.JSONDecodeError:
                        continue
                    message = payload.get("message") or ""
                    if message and payload.get("event", "message") == "message":
                        handle_reply(message)
        except Exception as exc:  # noqa: BLE001 — stay up; log without topics
            print(f"approvals listen error: {type(exc).__name__}", file=sys.stderr)
            time.sleep(poll_seconds)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--once", action="store_true", help="poll recent replies once and exit")
    a = ap.parse_args(argv)
    if a.once:
        n = poll_once()
        print(f"handled {n} replies")
        return 0
    listen_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
