"""The smallest agent loop: model turn, optional tool turn, repeat."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from opsdesk.model import (
    ModelResponse,
    ToolSpec,
    assistant_message,
    complete,
    tool_result_message,
)


@dataclass(frozen=True)
class Limits:
    max_steps: int = 4
    max_input_tokens: int = 2000
    repeat_tool_limit: int = 2


@dataclass(frozen=True)
class RegisteredTool:
    spec: ToolSpec
    fn: Callable[..., object]


@dataclass(frozen=True)
class RunResult:
    final_text: str
    steps: tuple[str, ...]
    stop_reason: str
    messages: tuple[dict[str, object], ...]


def add(a: int, b: int) -> int:
    return a + b


ADD = RegisteredTool(
    spec=ToolSpec(
        name="add",
        description="Add two integers and return the sum.",
        parameters={
            "type": "object",
            "properties": {
                "a": {"type": "integer"},
                "b": {"type": "integer"},
            },
            "required": ["a", "b"],
        },
    ),
    fn=add,
)


def run(
    messages: list[dict[str, object]],
    tools: tuple[RegisteredTool, ...],
    limits: Limits,
    *,
    call: Callable[..., ModelResponse] | None = None,
    temperature: float = 0,
    release: object | None = None,
) -> RunResult:
    """Stop for a final answer, a step limit, a repeated tool call, or a token budget."""
    if limits.max_steps < 1:
        raise ValueError("max_steps must be at least 1")
    if limits.repeat_tool_limit < 1:
        raise ValueError("repeat_tool_limit must be at least 1")
    caller = call or complete
    by_name = {tool.spec.name: tool for tool in tools}
    specs = tuple(tool.spec for tool in tools)
    conversation = list(messages)
    steps: list[str] = []
    seen_calls: dict[tuple[str, str], int] = {}
    input_tokens = 0
    for _turn in range(limits.max_steps):
        if input_tokens > limits.max_input_tokens:
            return _stopped(conversation, steps, "budget")
        response = caller(
            conversation,
            tools=specs,
            temperature=temperature,
            release=release,
        )
        input_tokens += response.input_tokens
        conversation.append(assistant_message(response))
        if not response.tool_calls:
            steps.append("final")
            return RunResult(
                final_text=response.text,
                steps=tuple(steps),
                stop_reason="final",
                messages=tuple(conversation),
            )
        for tool_call in response.tool_calls:
            key = _call_key(tool_call.name, tool_call.arguments)
            seen_calls[key] = seen_calls.get(key, 0) + 1
            if seen_calls[key] >= limits.repeat_tool_limit:
                steps.append(f"repeat {tool_call.name}")
                return _stopped(conversation, steps, "repeat_tool")
            result = _invoke(by_name, tool_call.name, tool_call.arguments)
            conversation.append(tool_result_message(tool_call.name, result))
            steps.append(f"tool {tool_call.name} -> {result}")
        if input_tokens > limits.max_input_tokens:
            return _stopped(conversation, steps, "budget")
    return _stopped(conversation, steps, "max_steps")


def _stopped(
    conversation: list[dict[str, object]],
    steps: list[str],
    stop_reason: str,
) -> RunResult:
    return RunResult(
        final_text="",
        steps=tuple(steps),
        stop_reason=stop_reason,
        messages=tuple(conversation),
    )


def _call_key(name: str, arguments: Mapping[str, object]) -> tuple[str, str]:
    return name, json.dumps(dict(arguments), sort_keys=True)


def _invoke(
    tools: Mapping[str, RegisteredTool],
    name: str,
    arguments: Mapping[str, object],
) -> str:
    tool = tools.get(name)
    if tool is None:
        raise KeyError(name)
    if name == "add":
        value = tool.fn(a=_as_int(arguments["a"]), b=_as_int(arguments["b"]))
        return str(value)
    return str(tool.fn(**arguments))


def _as_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise TypeError(f"expected an integer, got {value!r}")
    return int(value)
