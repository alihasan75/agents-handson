"""The smallest agent loop: model turn, optional tool turn, repeat."""

from __future__ import annotations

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
    max_model_turns: int = 4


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
    """Stop at a final answer or after limits.max_model_turns model calls."""
    if limits.max_model_turns < 1:
        raise ValueError("max_model_turns must be at least 1")
    caller = call or complete
    by_name = {tool.spec.name: tool for tool in tools}
    specs = tuple(tool.spec for tool in tools)
    conversation = list(messages)
    steps: list[str] = []
    for turn in range(limits.max_model_turns):
        response = caller(
            conversation,
            tools=specs,
            temperature=temperature,
            release=release,
        )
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
            result = _invoke(by_name, tool_call.name, tool_call.arguments)
            conversation.append(tool_result_message(tool_call.name, result))
            steps.append(f"tool {tool_call.name} -> {result}")
        if turn == limits.max_model_turns - 1:
            break
    return RunResult(
        final_text="",
        steps=tuple(steps),
        stop_reason="max_steps",
        messages=tuple(conversation),
    )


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
