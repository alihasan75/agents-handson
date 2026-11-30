"""42 is only the final answer after the add tool result is in the messages."""

from opsdesk.model import ModelResponse, ToolCall
from opsdesk.loop import ADD, Limits, run


def _response(text: str, tool_calls: tuple[ToolCall, ...] = ()) -> ModelResponse:
    return ModelResponse(
        text=text,
        input_tokens=1,
        output_tokens=1,
        latency_ms=1,
        model="fake",
        finish_reason="stop",
        tool_calls=tool_calls,
    )


def test_answer_follows_the_tool_result() -> None:
    seen: list[list[dict[str, object]]] = []

    def call(messages: list[dict[str, object]], **_: object) -> ModelResponse:
        seen.append(list(messages))
        if not any(message.get("role") == "tool" for message in messages):
            return _response("", (ToolCall("add", {"a": 17, "b": 25}),))
        return _response("42")

    result = run(
        [{"role": "user", "content": "What is 17 + 25?"}],
        (ADD,),
        Limits(max_steps=4),
        call=call,
    )

    assert result.stop_reason == "final"
    assert result.final_text == "42"
    roles = [message["role"] for message in result.messages]
    assert roles == ["user", "assistant", "tool", "assistant"]
    tool_at = roles.index("tool")
    assert result.messages[tool_at]["content"] == "42"
    before_tool = " ".join(str(message.get("content") or "") for message in result.messages[:tool_at])
    assert "42" not in before_tool
    assert len(seen) == 2
    assert any(message.get("role") == "tool" for message in seen[1])


def test_loop_stops_after_four_model_turns() -> None:
    calls = 0

    def call(messages: list[dict[str, object]], **_: object) -> ModelResponse:
        nonlocal calls
        calls += 1
        return _response("", (ToolCall("add", {"a": calls, "b": 1}),))

    result = run(
        [{"role": "user", "content": "keep adding"}],
        (ADD,),
        Limits(max_steps=4),
        call=call,
    )

    assert calls == 4
    assert result.stop_reason == "max_steps"
    assert result.final_text == ""
    assert result.steps == (
        "tool add -> 2",
        "tool add -> 3",
        "tool add -> 4",
        "tool add -> 5",
    )
