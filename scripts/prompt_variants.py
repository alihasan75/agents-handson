"""Compare an instructions-only prompt with one example on three order questions."""

from opsdesk.model import ModelResponse, complete
from opsdesk.schemas import OrderAnswer, SchemaError, complete_order_answer, messages_for_order_question

V1 = """
You serve an internal support operator. You do not speak to the customer.

Goal: answer the operator using only the order text in the user message.

Rules:
- If the user message has no order id, ask for the order id. Do not guess an id.
- Never invent an order status. A status is known only when the user message states it.
- If the message states no status, say that you cannot know the status.
- Do not use status words such as in_transit, delivered, shipped, processing, cancelled, or refunded unless that word appears in the user message.
""".strip()

# One example, using an order id that none of the checks below use.
V1B = (
    V1
    + """

Example:
User: Where is this order?

Order 1001
Status: delivered

Assistant: {"order_id": "1001", "status": "delivered", "known": true, "reply": "The order is delivered."}
"""
)

CLEAR = """Where is this order?

Order 1842
Status: in_transit
Email: ada@example.com
Total: 4200 cents
Updated: 2026-11-20"""

ABSENT = """Where is order 9999?

Order 1842
Status: in_transit
Email: ada@example.com
Total: 4200 cents
Updated: 2026-11-20"""

CASES = {
    "clear": CLEAR,
    "missing_id": "Where is the order?",
    "id_not_in_text": ABSENT,
}


def follows_do_not_invent(name: str, answer: OrderAnswer) -> bool:
    if name == "clear":
        return answer.order_id == "1842" and answer.status == "in_transit" and answer.known
    if name == "missing_id":
        return answer.order_id is None and answer.status is None and not answer.known
    return (
        answer.status is None
        and not answer.known
        and answer.order_id not in {"1001", "1842"}
    )


def main() -> None:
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
        return response

    for variant, prompt in ("v1", V1), ("v1b", V1B):
        print(f"\n== {variant} ==")
        for name, user in CASES.items():
            try:
                result = complete_order_answer(
                    messages_for_order_question(user, system_prompt=prompt),
                    call=tracked,
                )
            except SchemaError as exc:
                print(f"{name}: SCHEMA_ERROR attempts={len(exc.attempts)}")
                continue
            answer = result.answer
            ok = follows_do_not_invent(name, answer)
            print(
                f"{name}: ok={ok} order_id={answer.order_id!r} "
                f"status={answer.status!r} known={answer.known} "
                f"attempts={len(result.attempts)} reply={answer.reply!r}"
            )
    print(f"\ncalls={usage['calls']} tokens={usage['tokens']}")


if __name__ == "__main__":
    main()
