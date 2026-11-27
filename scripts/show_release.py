"""Log the prompt hash and model, then show that one word changes the hash."""

import tempfile
from pathlib import Path

from opsdesk.model import complete, current_model
from opsdesk.release import load_release

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "opsdesk_v1.md"


def call(prompt: Path, *, prompt_id: str | None = None) -> tuple[str, int]:
    release = load_release(prompt, model=current_model(), prompt_id=prompt_id)
    response = complete(
        [
            {"role": "system", "content": release.text},
            {"role": "user", "content": "Reply with the single word: pong"},
        ],
        release=release,
        temperature=0,
        max_output_tokens=16,
    )
    tokens = response.input_tokens + response.output_tokens
    print(f"text={response.text!r} tokens={tokens}")
    return release.prompt_sha256, tokens


def main() -> None:
    original_hash, original_tokens = call(PROMPT)
    source = PROMPT.read_text(encoding="utf-8")
    changed = source.replace("customer", "customers", 1)
    if changed == source:
        raise SystemExit("the prompt has no word to change")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "opsdesk_v1.md"
        path.write_text(changed, encoding="utf-8")
        changed_hash, changed_tokens = call(path, prompt_id="opsdesk_v1")
    if original_hash == changed_hash:
        raise SystemExit("hash did not change")
    print(f"hash_changed=true tokens={original_tokens + changed_tokens}")


if __name__ == "__main__":
    main()
