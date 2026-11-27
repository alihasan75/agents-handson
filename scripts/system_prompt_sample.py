"""Send prompts/opsdesk_v1.md as the system message on a model call.

release.py loads that file and names its bytes. complete() sends the text
and prints the prompt id, hash, and model on one line.
"""

from pathlib import Path

from opsdesk.model import complete, current_model
from opsdesk.release import load_release

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "opsdesk_v1.md"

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
    release = load_release(PROMPT, model=current_model())
    for name, user in CASES.items():
        result = complete(
            [
                {"role": "system", "content": release.text},
                {"role": "user", "content": user},
            ],
            release=release,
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
