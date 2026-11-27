"""The logged release names the prompt bytes that were sent."""

import hashlib
from pathlib import Path

import pytest

from opsdesk.model import ModelError, complete
from opsdesk.release import load_release


def test_load_release_names_prompt_and_model() -> None:
    path = Path("prompts/opsdesk_v1.md")
    release = load_release(path, model="gemma4:e4b")
    record = release.as_dict()

    assert record == {
        "prompt_id": "opsdesk_v1",
        "prompt_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "model": "gemma4:e4b",
    }
    assert release.text == path.read_text(encoding="utf-8")


def test_one_word_changes_the_hash(tmp_path: Path) -> None:
    source = Path("prompts/opsdesk_v1.md").read_text(encoding="utf-8")
    original = tmp_path / "opsdesk_v1.md"
    changed = tmp_path / "opsdesk_v1_changed.md"
    original.write_text(source, encoding="utf-8")
    changed.write_text(source.replace("customer", "customers", 1), encoding="utf-8")

    before = load_release(original, model="gemma4:e4b")
    after = load_release(changed, model="gemma4:e4b", prompt_id="opsdesk_v1")

    assert before.prompt_sha256 != after.prompt_sha256
    assert before.prompt_id == after.prompt_id == "opsdesk_v1"
    assert after.model == "gemma4:e4b"


def test_mismatched_model_is_rejected() -> None:
    release = load_release(Path("prompts/opsdesk_v1.md"), model="other-model")
    with pytest.raises(ModelError, match="does not match"):
        complete(
            [{"role": "user", "content": "ping"}],
            release=release,
            model="gemma4:e4b",
        )
