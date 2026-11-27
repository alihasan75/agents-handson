"""Invalid model text never comes back as a plain string."""

import json

import pytest

from opsdesk.model import ModelResponse
from opsdesk.schemas import (
    OrderAnswer,
    SchemaError,
    complete_order_answer,
    parse_order_answer,
)


def _response(text: str) -> ModelResponse:
    return ModelResponse(
        text=text,
        input_tokens=1,
        output_tokens=1,
        latency_ms=1,
        model="fake",
        finish_reason="stop",
    )


def test_parse_order_answer_accepts_schema() -> None:
    answer = parse_order_answer(
        json.dumps(
            {
                "order_id": "1842",
                "status": "in_transit",
                "known": True,
                "reply": "The order is in_transit.",
            }
        )
    )
    assert answer == OrderAnswer(
        order_id="1842",
        status="in_transit",
        known=True,
        reply="The order is in_transit.",
    )


def test_parse_order_answer_rejects_unknown_status() -> None:
    with pytest.raises(Exception):
        parse_order_answer(
            json.dumps(
                {
                    "order_id": "1842",
                    "status": "on_the_truck",
                    "known": True,
                    "reply": "The order is on the truck.",
                }
            )
        )


def test_retry_once_then_return_order_answer() -> None:
    bad = json.dumps(
        {
            "order_id": "1842",
            "status": "on_the_truck",
            "known": True,
            "reply": "The order is on the truck.",
        }
    )
    good = json.dumps(
        {
            "order_id": "1842",
            "status": "in_transit",
            "known": True,
            "reply": "The order is in_transit.",
        }
    )
    seen: list[list[dict[str, str]]] = []

    def call(messages: list[dict[str, str]], **_: object) -> ModelResponse:
        seen.append(messages)
        return _response(bad if len(seen) == 1 else good)

    result = complete_order_answer(
        [{"role": "user", "content": "Where is order 1842?"}],
        call=call,
    )

    assert isinstance(result.answer, OrderAnswer)
    assert not isinstance(result.answer, str)
    assert result.answer.status == "in_transit"
    assert len(result.attempts) == 2
    assert "on_the_truck" in seen[1][-1]["content"]


def test_second_failure_raises_schema_error() -> None:
    prose = "The order is in_transit."

    def call(messages: list[dict[str, str]], **_: object) -> ModelResponse:
        return _response(prose)

    with pytest.raises(SchemaError) as caught:
        complete_order_answer([{"role": "user", "content": "Where?"}], call=call)

    assert caught.value.attempts == (prose, prose)
    assert not isinstance(caught.value, OrderAnswer)
