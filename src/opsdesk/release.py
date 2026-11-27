"""A release is the exact prompt bytes plus the model id."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Release:
    prompt_id: str
    prompt_sha256: str
    model: str
    text: str

    def as_dict(self) -> dict[str, str]:
        return {
            "prompt_id": self.prompt_id,
            "prompt_sha256": self.prompt_sha256,
            "model": self.model,
        }

    def log_line(self) -> str:
        fields = self.as_dict()
        return (
            f"release prompt_id={fields['prompt_id']} "
            f"prompt_sha256={fields['prompt_sha256']} "
            f"model={fields['model']}"
        )


def load_release(path: Path, *, model: str, prompt_id: str | None = None) -> Release:
    """Hash the file bytes. The hash names this prompt, not a trimmed copy."""
    if not model.strip():
        raise ValueError("model must be set")
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    return Release(
        prompt_id=prompt_id or path.stem,
        prompt_sha256=hashlib.sha256(raw).hexdigest(),
        model=model,
        text=text,
    )
