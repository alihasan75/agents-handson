"""Saving a session keeps the tool result, and loading it returns the same messages."""

import json
from pathlib import Path

from opsdesk.release import Release
from opsdesk.session import load_session, save_session, without_tool_results


def test_session_roundtrip_keeps_the_tool_result(tmp_path: Path) -> None:
    release = Release(
        prompt_id="add_v1",
        prompt_sha256="abc",
        model="gemma4:e4b",
        text="prompt",
    )
    messages = [
        {"role": "user", "content": "What is 17 + 25?"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"type": "function", "function": {"name": "add", "arguments": {"a": 17, "b": 25}}}
            ],
        },
        {"role": "tool", "name": "add", "content": "42"},
        {"role": "assistant", "content": "The sum is 42."},
    ]
    path = tmp_path / "sessions" / "add-17-25.json"
    save_session(
        path,
        session_id="add-17-25",
        messages=messages,
        release=release,
        stop_reason="final",
    )

    loaded = load_session(path)
    assert loaded["stop_reason"] == "final"
    assert loaded["release"] == {
        "prompt_id": "add_v1",
        "prompt_sha256": "abc",
        "model": "gemma4:e4b",
    }
    assert loaded["messages"] == messages
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert any(message["role"] == "tool" and message["content"] == "42" for message in raw["messages"])


def test_without_tool_results_drops_only_tool_messages() -> None:
    messages = [
        {"role": "user", "content": "What is 17 + 25?"},
        {"role": "tool", "name": "add", "content": "42"},
        {"role": "assistant", "content": "The sum is 42."},
    ]
    kept = without_tool_results(messages)
    assert [message["role"] for message in kept] == ["user", "assistant"]
