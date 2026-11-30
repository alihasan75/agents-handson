"""Run the add loop once and print the message order."""

from opsdesk.loop import ADD, Limits, run
from opsdesk.model import ModelResponse, ToolSpec, complete


def main() -> None:
    usage = {"calls": 0, "tokens": 0}

    def tracked(
        messages: list[dict[str, object]],
        *,
        tools: tuple[ToolSpec, ...] = (),
        temperature: float = 0,
    ) -> ModelResponse:
        response = complete(messages, tools=tools, temperature=temperature)
        usage["calls"] += 1
        usage["tokens"] += response.input_tokens + response.output_tokens
        return response

    result = run(
        [
            {
                "role": "system",
                "content": (
                    "You compute a sum only by calling the add tool. "
                    "Do not state the sum until the tool result is in the conversation."
                ),
            },
            {"role": "user", "content": "What is 17 + 25?"},
        ],
        (ADD,),
        Limits(max_model_turns=4),
        call=tracked,
    )
    for index, message in enumerate(result.messages, start=1):
        print(f"{index} role={message['role']} content={message.get('content')!r}")
        if message.get("tool_calls"):
            print(f"   tool_calls={message['tool_calls']}")
    print(f"final_text={result.final_text!r} stop_reason={result.stop_reason}")
    print(f"calls={usage['calls']} tokens={usage['tokens']}")
    tool_at = next(
        index for index, message in enumerate(result.messages) if message["role"] == "tool"
    )
    before = " ".join(
        str(message.get("content") or "") for message in result.messages[:tool_at]
    )
    if "42" in before or "42" not in result.final_text or result.stop_reason != "final":
        raise SystemExit("42 did not appear only after the tool result")


if __name__ == "__main__":
    main()
