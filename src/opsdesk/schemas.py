"""Order answers the rest of the program can branch on."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from opsdesk.model import ModelResponse, complete

OrderStatus = Literal["in_transit", "delivered", "processing", "cancelled", "refunded"]


class SchemaError(ValueError):
    """The model did not produce a valid OrderAnswer after one repair."""

    def __init__(self, message: str, *, attempts: tuple[str, ...]) -> None:
        super().__init__(message)
        self.attempts = attempts


class OrderAnswer(BaseModel):
    order_id: str | None = Field(min_length=1)
    status: OrderStatus | None
    known: bool
    reply: str = Field(min_length=1)

    @model_validator(mode="after")
    def status_matches_known(self) -> OrderAnswer:
        if self.known and (self.order_id is None or self.status is None):
            raise ValueError("known is true only when order_id and status are present")
        if not self.known and self.status is not None:
            raise ValueError("status must be null when known is false")
        return self


@dataclass(frozen=True)
class OrderAnswerResult:
    answer: OrderAnswer
    attempts: tuple[str, ...]


def parse_order_answer(text: str) -> OrderAnswer:
    """Parse model text into OrderAnswer. Raises if it is not valid JSON for the schema."""
    payload = json.loads(_json_text(text))
    return OrderAnswer.model_validate(payload)


def messages_for_order_question(user_text: str, *, system_prompt: str) -> list[dict[str, str]]:
    schema = json.dumps(OrderAnswer.model_json_schema())
    system = (
        system_prompt.strip()
        + "\n\nReply with one JSON object only, matching this schema. No markdown.\n"
        + schema
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_text},
    ]


def complete_order_answer(
    messages: list[dict[str, str]],
    *,
    call: Callable[..., ModelResponse] | None = None,
    temperature: float = 0,
    max_output_tokens: int = 200,
) -> OrderAnswerResult:
    """Call the model, parse OrderAnswer, and retry once with the validation error."""
    caller = call or complete
    conversation = list(messages)
    attempts: list[str] = []
    last_error: Exception | None = None
    for _ in range(2):
        response = caller(
            conversation,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        attempts.append(response.text)
        try:
            answer = parse_order_answer(response.text)
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = exc
            conversation = [
                *conversation,
                {"role": "assistant", "content": response.text},
                {"role": "user", "content": _repair_message(exc)},
            ]
            continue
        return OrderAnswerResult(answer=answer, attempts=tuple(attempts))
    raise SchemaError(str(last_error), attempts=tuple(attempts))


def _json_text(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.splitlines()
    if len(lines) >= 2 and lines[-1].startswith("```"):
        return "\n".join(lines[1:-1]).strip()
    return stripped


def _repair_message(exc: Exception) -> str:
    return (
        "That response failed schema validation. "
        f"Error: {exc}. "
        "Reply with one corrected JSON object only."
    )
