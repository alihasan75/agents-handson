"""Each non-final stop can be forced without a network call."""

from opsdesk.loop import ADD, Limits, run
from opsdesk.model import ModelResponse, ToolCall


def _response(
    text: str,
    tool_calls: tuple[ToolCall, ...] = (),
    *,
    input_tokens: int = 1,
) -> ModelResponse:
    return ModelResponse(
        text=text,
        input_tokens=input_tokens,
        output_tokens=1,
        latency_ms=1,
        model="fake",
        finish_reason="stop",
        tool_calls=tool_calls,
    )


def test_repeat_tool_stops_before_the_second_execution() -> None:
    calls = 0

    def call(messages: list[dict[str, object]], **_: object) -> ModelResponse:
        nonlocal calls
        calls += 1
        return _response("", (ToolCall("add", {"b": 1, "a": 1}),))

    result = run(
        [{"role": "user", "content": "add one and one again"}],
        (ADD,),
        Limits(max_steps=4, repeat_tool_limit=2, max_input_tokens=2000),
        call=call,
    )

    assert result.stop_reason == "repeat_tool"
    assert calls == 2
    assert result.steps == ("tool add -> 2", "repeat add")
    assert sum(message.get("role") == "tool" for message in result.messages) == 1


def test_max_steps_stops_when_each_call_is_different() -> None:
    calls = 0

    def call(messages: list[dict[str, object]], **_: object) -> ModelResponse:
        nonlocal calls
        calls += 1
        return _response("", (ToolCall("add", {"a": calls, "b": 0}),))

    result = run(
        [{"role": "user", "content": "keep going"}],
        (ADD,),
        Limits(max_steps=3, repeat_tool_limit=2, max_input_tokens=2000),
        call=call,
    )

    assert result.stop_reason == "max_steps"
    assert calls == 3
    assert result.final_text == ""


def test_budget_stops_a_chatty_loop_and_lets_a_short_add_finish() -> None:
    chatty_calls = 0

    def chatty(messages: list[dict[str, object]], **_: object) -> ModelResponse:
        nonlocal chatty_calls
        chatty_calls += 1
        return _response(
            "",
            (ToolCall("add", {"a": chatty_calls, "b": 5}),),
            input_tokens=80,
        )

    chatty_result = run(
        [{"role": "user", "content": "a long prompt " * 40}],
        (ADD,),
        Limits(max_steps=4, max_input_tokens=100, repeat_tool_limit=2),
        call=chatty,
    )

    assert chatty_result.stop_reason == "budget"
    assert chatty_calls == 2

    def normal(messages: list[dict[str, object]], **_: object) -> ModelResponse:
        if any(message.get("role") == "tool" for message in messages):
            return _response("42", input_tokens=10)
        return _response("", (ToolCall("add", {"a": 17, "b": 25}),), input_tokens=10)

    normal_result = run(
        [{"role": "user", "content": "What is 17 + 25?"}],
        (ADD,),
        Limits(max_steps=4, max_input_tokens=100, repeat_tool_limit=2),
        call=normal,
    )

    assert normal_result.stop_reason == "final"
    assert normal_result.final_text == "42"
