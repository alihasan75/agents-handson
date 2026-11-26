"""Send prompts/opsdesk_v1.md as the system message on a model call.

complete() does not load that file. This script reads it and passes the
text as role "system", next to the operator's user message.
"""

from pathlib import Path

from opsdesk.model import complete

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = (ROOT / "prompts" / "opsdesk_v1.md").read_text(encoding="utf-8").strip()

ORDER = """Order 1842
Status: in_transit
Email: ada@example.com
Total: 4200 cents
Updated: 2026-11-20"""

CASES = {
    "with_order": f"Where is this order?\n\n{ORDER}",
    "no_order": "Where is the order?",
}


def main() -> None:
    for name, user in CASES.items():
        result = complete(
            [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": user},
            ],
            temperature=0,
            max_output_tokens=160,
        )
        print(f"== {name} ==")
        print(
            f"input_tokens={result.input_tokens} "
            f"output_tokens={result.output_tokens} "
            f"finish={result.finish_reason}"
        )
        print(result.text)
        print()


if __name__ == "__main__":
    main()
