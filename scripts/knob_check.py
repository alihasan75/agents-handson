"""Change one sampling knob at a time on the same policy prompt."""

from opsdesk.model import ModelResponse, complete

# Ten short policy lines. The prompt asks for exactly three of them.
POLICY = """
A full refund is allowed when the shipment is more than five days late.
A damaged item can be refunded for the item price after a photo is on file.
Opened software cannot be refunded.
Shipping fees are refunded only when we caused the delay.
A partial refund cannot exceed the captured order total.
A refund request must include the order id.
Refunds are proposed to an operator and are not sent automatically.
The same order cannot be refunded twice.
An out-of-policy goodwill refund requires a supervisor.
If the order id is missing, ask for it before discussing a refund.
""".strip()

PROMPT = f"List exactly three refund rules from this text.\n\n{POLICY}"

# A finished answer is about 52 tokens. 80 leaves room to see temperature.
COMPARE_MAX_OUTPUT_TOKENS = 80
# Cuts the answer mid-sentence. Used only for the cap check.
TRUNCATE_MAX_OUTPUT_TOKENS = 24


def run_once(temperature: float, max_output_tokens: int) -> ModelResponse:
    return complete(
        [{"role": "user", "content": PROMPT}],
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )


def print_result(index: int, result: ModelResponse) -> None:
    print(
        f"run {index} "
        f"input_tokens={result.input_tokens} "
        f"output_tokens={result.output_tokens} "
        f"finish={result.finish_reason} "
        f"latency_ms={result.latency_ms:.0f}"
    )
    print(result.text)
    print("---")


def main() -> None:
    print(
        f"\n== knob: temperature | max_output_tokens {COMPARE_MAX_OUTPUT_TOKENS} =="
    )
    for temperature in (0.0, 0.8):
        print(f"\n-- temperature {temperature} --")
        for index in range(1, 6):
            print_result(index, run_once(temperature, COMPARE_MAX_OUTPUT_TOKENS))

    print(
        f"\n== knob: max_output_tokens {TRUNCATE_MAX_OUTPUT_TOKENS} "
        "| temperature held at each value for one call =="
    )
    for temperature in (0.0, 0.8):
        print(f"\n-- temperature {temperature} --")
        print_result(1, run_once(temperature, TRUNCATE_MAX_OUTPUT_TOKENS))


if __name__ == "__main__":
    main()
