"""One measured chat completion against the local model server."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import httpx

from opsdesk.release import Release

_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_TIMEOUT_S = 30.0


class ModelTimeout(TimeoutError):
    """The model provider did not respond before the deadline."""


class ModelError(RuntimeError):
    """The provider returned an error or an unusable payload."""


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: Mapping[str, object]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: Mapping[str, object]


@dataclass(frozen=True)
class ModelResponse:
    text: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    model: str
    finish_reason: str
    tool_calls: tuple[ToolCall, ...] = ()


def complete(
    messages: list[dict[str, object]],
    *,
    timeout_s: float = _DEFAULT_TIMEOUT_S,
    base_url: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
    max_output_tokens: int | None = None,
    release: Release | None = None,
    tools: tuple[ToolSpec, ...] = (),
) -> ModelResponse:
    """Call the chat model once and return text, token counts, and latency."""
    if not messages:
        raise ModelError("messages must not be empty")
    if max_output_tokens is not None and max_output_tokens < 1:
        raise ModelError("max_output_tokens must be at least 1")

    configured_base_url, configured_model = _settings()
    base_url = (base_url or configured_base_url).rstrip("/")
    if release is not None and model is not None and model != release.model:
        raise ModelError("model does not match the release")
    model_name = release.model if release is not None else (model or configured_model)
    if release is not None:
        print(release.log_line(), flush=True)
    options: dict[str, float | int] = {}
    if temperature is not None:
        options["temperature"] = temperature
    if max_output_tokens is not None:
        options["num_predict"] = max_output_tokens
    payload: dict[str, object] = {
        "model": model_name,
        "messages": messages,
        "stream": False,
        # This model can spend tokens on hidden reasoning. The measured
        # completion is the visible reply.
        "think": False,
        "keep_alive": "10m",
    }
    if options:
        payload["options"] = options
    if tools:
        payload["tools"] = [_provider_tool(tool) for tool in tools]
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_s) as client:
            response = client.post(f"{base_url}/api/chat", json=payload)
    except httpx.TimeoutException as exc:
        raise ModelTimeout(f"model call exceeded {timeout_s:.1f}s") from exc
    except httpx.HTTPError as exc:
        raise ModelError(f"model request failed: {exc}") from exc

    latency_ms = (time.perf_counter() - started) * 1000
    if response.status_code != 200:
        detail = response.text[:300]
        raise ModelError(f"model provider returned HTTP {response.status_code}: {detail}")

    body = response.json()
    message = body.get("message") or {}
    if not isinstance(message, dict):
        raise ModelError("model response did not include a message")
    text = message.get("content")
    if text is None:
        text = ""
    if not isinstance(text, str):
        raise ModelError("model response content must be a string")
    tool_calls = _tool_calls(message)
    if text == "" and not tool_calls:
        raise ModelError("model response did not include message content")
    try:
        input_tokens = int(body["prompt_eval_count"])
        output_tokens = int(body["eval_count"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ModelError("model response did not include token counts") from exc

    return ModelResponse(
        text=text,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
        model=str(body.get("model") or model_name),
        finish_reason=str(body.get("done_reason") or "unknown"),
        tool_calls=tool_calls,
    )


def assistant_message(response: ModelResponse) -> dict[str, object]:
    """Provider-shaped assistant turn. Callers do not build tool-call JSON."""
    message: dict[str, object] = {"role": "assistant", "content": response.text}
    if response.tool_calls:
        message["tool_calls"] = [
            {
                "type": "function",
                "function": {
                    "name": call.name,
                    "arguments": dict(call.arguments),
                },
            }
            for call in response.tool_calls
        ]
    return message


def tool_result_message(name: str, content: str) -> dict[str, object]:
    """Provider-shaped tool result. The loop only supplies the name and text."""
    return {"role": "tool", "name": name, "content": content}


def _provider_tool(tool: ToolSpec) -> dict[str, object]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": dict(tool.parameters),
        },
    }


def _tool_calls(message: Mapping[str, object]) -> tuple[ToolCall, ...]:
    raw = message.get("tool_calls") or []
    if not isinstance(raw, list):
        raise ModelError("tool_calls must be a list")
    calls: list[ToolCall] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ModelError("tool call must be an object")
        function = item.get("function") or item
        if not isinstance(function, dict):
            raise ModelError("tool call function must be an object")
        name = function.get("name")
        arguments = function.get("arguments") or {}
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError as exc:
                raise ModelError("tool call arguments are not valid JSON") from exc
        if not isinstance(name, str) or not name:
            raise ModelError("tool call is missing a name")
        if not isinstance(arguments, dict):
            raise ModelError("tool call arguments must be an object")
        calls.append(ToolCall(name=name, arguments=arguments))
    return tuple(calls)


def current_model() -> str:
    _, model_name = _settings()
    return model_name


def _settings() -> tuple[str, str]:
    _load_env_file(_ROOT / ".env")
    base_url = os.environ.get("MODEL_BASE_URL", "").strip()
    model_name = os.environ.get("MODEL_NAME", "").strip()
    if not base_url or not model_name:
        raise ModelError("MODEL_BASE_URL and MODEL_NAME must be set")
    return base_url, model_name


def _load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> None:
    result = complete(
        [{"role": "user", "content": "Reply with the single word: pong"}]
    )
    print(
        f"text={result.text!r} "
        f"input_tokens={result.input_tokens} "
        f"output_tokens={result.output_tokens} "
        f"latency_ms={result.latency_ms:.1f} "
        f"model={result.model}"
    )


if __name__ == "__main__":
    main()
