"""A saved run is the messages, the release, and the stop reason."""

from __future__ import annotations

import json
from pathlib import Path

from opsdesk.release import Release


def save_session(
    path: Path,
    *,
    session_id: str,
    messages: list[dict[str, object]],
    release: Release,
    stop_reason: str,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "id": session_id,
        "release": release.as_dict(),
        "stop_reason": stop_reason,
        "messages": messages,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def load_session(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("session file must be an object")
    return payload


def without_tool_results(messages: list[dict[str, object]]) -> list[dict[str, object]]:
    return [message for message in messages if message.get("role") != "tool"]
