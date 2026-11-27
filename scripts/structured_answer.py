"""Ask for an OrderAnswer and save one valid sample and one repaired sample."""

import json
from pathlib import Path

from opsdesk.model import ModelResponse, complete
from opsdesk.schemas import complete_order_answer, messages_for_order_question

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = (ROOT / "prompts" / "opsdesk_v1.md").read_text(encoding="utf-8")
SAMPLES = ROOT / "var" / "samples"
ORDER = """Where is this order?

Order 1842
Status: in_transit
Email: ada@example.com
Total: 4200 cents
Updated: 2026-11-20"""
REJECTED = json.dumps(
    {
        "order_id": "1842",
        "status": "on_the_truck",
        "known": True,
        "reply": "The order is on the truck.",
    }
)


def main() -> None:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    usage = {"calls": 0, "tokens": 0}

    def tracked(
        messages: list[dict[str, str]],
        *,
        temperature: float = 0,
        max_output_tokens: int = 200,
    ) -> ModelResponse:
        response = complete(
            messages,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        usage["calls"] += 1
        usage["tokens"] += response.input_tokens + response.output_tokens
        print(
            f"call input_tokens={response.input_tokens} "
            f"output_tokens={response.output_tokens} finish={response.finish_reason}"
        )
        print(response.text)
        print("---")
        return response

    valid = complete_order_answer(
        messages_for_order_question(ORDER, system_prompt=SYSTEM),
        call=tracked,
    )
    (SAMPLES / "valid.json").write_text(
        json.dumps(valid.answer.model_dump(), indent=2) + "\n",
        encoding="utf-8",
    )

    state = {"used": False}

    def reject_once(
        messages: list[dict[str, str]],
        *,
        temperature: float = 0,
        max_output_tokens: int = 200,
    ) -> ModelResponse:
        if not state["used"]:
            state["used"] = True
            return ModelResponse(
                text=REJECTED,
                input_tokens=0,
                output_tokens=0,
                latency_ms=0,
                model="fixture",
                finish_reason="stop",
            )
        return tracked(
            messages,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

    repaired = complete_order_answer(
        messages_for_order_question(ORDER, system_prompt=SYSTEM),
        call=reject_once,
    )
    (SAMPLES / "repaired.json").write_text(
        json.dumps(
            {
                "rejected": json.loads(REJECTED),
                "answer": repaired.answer.model_dump(),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"calls={usage['calls']} tokens={usage['tokens']}")
    print(f"valid known={valid.answer.known} status={valid.answer.status}")
    print(f"repaired known={repaired.answer.known} status={repaired.answer.status}")


if __name__ == "__main__":
    main()
