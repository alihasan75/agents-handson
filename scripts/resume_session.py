"""Save a run, resume it, then show that dropping the tool result gets worse."""

import json
from pathlib import Path

from opsdesk.loop import ADD, Limits, run
from opsdesk.model import ModelResponse, ToolSpec, complete, current_model
from opsdesk.release import load_release
from opsdesk.session import load_session, save_session, without_tool_results

ROOT = Path(__file__).resolve().parents[1]
SESSION = ROOT / "var" / "sessions" / "add-17-25.json"
FOLLOW_UP = "Add 10 to that."


def main() -> None:
    release = load_release(ROOT / "prompts" / "add_v1.md", model=current_model())
    usage = {"calls": 0, "tokens": 0}

    def tracked(
        messages: list[dict[str, object]],
        *,
        tools: tuple[ToolSpec, ...] = (),
        temperature: float = 0,
        release: object = None,
    ) -> ModelResponse:
        response = complete(
            messages,
            tools=tools,
            temperature=temperature,
            release=release,  # type: ignore[arg-type]
        )
        usage["calls"] += 1
        usage["tokens"] += response.input_tokens + response.output_tokens
        return response

    first = run(
        [
            {"role": "system", "content": release.text},
            {"role": "user", "content": "What is 17 + 25?"},
        ],
        (ADD,),
        Limits(max_model_turns=4),
        call=tracked,
        release=release,
    )
    save_session(
        SESSION,
        session_id="add-17-25",
        messages=list(first.messages),
        release=release,
        stop_reason=first.stop_reason,
    )
    print("saved", SESSION)
    print("first", first.final_text, first.stop_reason)

    loaded = load_session(SESSION)
    resumed_messages = list(loaded["messages"])
    resumed_messages.append({"role": "user", "content": FOLLOW_UP})
    resumed = run(
        resumed_messages,
        (ADD,),
        Limits(max_model_turns=4),
        call=tracked,
        release=release,
    )
    print("resumed", _trace(resumed.messages))

    damaged_messages = without_tool_results(list(loaded["messages"]))
    damaged_messages.append({"role": "user", "content": FOLLOW_UP})
    damaged = run(
        damaged_messages,
        (ADD,),
        Limits(max_model_turns=4),
        call=tracked,
        release=release,
    )
    print("damaged", _trace(damaged.messages))

    original = load_session(SESSION)
    tool_back = any(
        message.get("role") == "tool" and message.get("content") == "42"
        for message in original["messages"]
    )
    resumed_uses_result = _called_add(resumed.messages, 42, 10)
    damaged_uses_result = _called_add(damaged.messages, 42, 10)

    # 100 is not 17 + 25. Only the stored tool message carries it.
    sentinel_messages = _replace_tool_content(list(loaded["messages"]), "100")
    sentinel_messages.append({"role": "user", "content": FOLLOW_UP})
    sentinel = run(
        sentinel_messages,
        (ADD,),
        Limits(max_model_turns=4),
        call=tracked,
        release=release,
    )
    print("sentinel", _trace(sentinel.messages))
    sentinel_dropped_messages = without_tool_results(
        _replace_tool_content(list(loaded["messages"]), "100")
    )
    sentinel_dropped_messages.append({"role": "user", "content": FOLLOW_UP})
    sentinel_dropped = run(
        sentinel_dropped_messages,
        (ADD,),
        Limits(max_model_turns=4),
        call=tracked,
        release=release,
    )
    print("sentinel_dropped", _trace(sentinel_dropped.messages))

    print(
        json.dumps(
            {
                "tool_result_restored": tool_back,
                "resumed_called_add_42_10": resumed_uses_result,
                "damaged_called_add_42_10": damaged_uses_result,
                "sentinel_called_add_100_10": _called_add(sentinel.messages, 100, 10),
                "sentinel_dropped_called_add_100_10": _called_add(
                    sentinel_dropped.messages, 100, 10
                ),
                "resumed_final": resumed.final_text,
                "damaged_final": damaged.final_text,
                "sentinel_final": sentinel.final_text,
                "sentinel_dropped_final": sentinel_dropped.final_text,
                "calls": usage["calls"],
                "tokens": usage["tokens"],
            }
        )
    )
    if not tool_back or not resumed_uses_result:
        raise SystemExit("resume did not use the stored session")
    if not _called_add(sentinel.messages, 100, 10):
        raise SystemExit("follow-up ignored a tool result it could not recompute")
    if _called_add(sentinel_dropped.messages, 100, 10):
        raise SystemExit("follow-up used a tool result that had been removed")


def _replace_tool_content(
    messages: list[dict[str, object]], content: str
) -> list[dict[str, object]]:
    replaced: list[dict[str, object]] = []
    for message in messages:
        if message.get("role") != "tool":
            replaced.append(message)
            continue
        updated = dict(message)
        updated["content"] = content
        replaced.append(updated)
    return replaced


def _called_add(messages: tuple[dict[str, object], ...] | list[dict[str, object]], left: int, right: int) -> bool:
    wanted = {left, right}
    for message in messages:
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            arguments = function.get("arguments") or {}
            if function.get("name") != "add":
                continue
            try:
                values = {int(arguments["a"]), int(arguments["b"])}
            except (KeyError, TypeError, ValueError):
                continue
            if values == wanted:
                return True
    return False


def _trace(messages: tuple[dict[str, object], ...]) -> str:
    parts: list[str] = []
    for message in messages:
        if message.get("role") == "tool":
            parts.append(f"tool:{message.get('content')}")
        calls = message.get("tool_calls") or []
        for call in calls:
            function = call.get("function") or {}
            parts.append(f"call:{function.get('name')}{function.get('arguments')}")
        if message.get("role") == "assistant" and message.get("content"):
            parts.append(f"final:{message.get('content')}")
    return " | ".join(parts)


if __name__ == "__main__":
    main()
