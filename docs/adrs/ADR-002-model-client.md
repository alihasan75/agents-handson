# ADR-002 Model client and release identity

Status: accepted

## Context

OpsDesk calls a local Ollama server. The HTTP client, the request JSON, and fields such as `think`, `keep_alive`, and `num_predict` are provider details. A Tuesday failure is only debuggable if the log names the exact prompt bytes and the model id that produced it.

Callers need a stable interface. They do not need the provider SDK.

## Decision

The model client is the function `complete` in `src/opsdesk/model.py`.

It accepts messages, a timeout (default 30 seconds), and optional temperature and max output tokens. It returns `ModelResponse`:

| Field | Meaning |
| --- | --- |
| `text` | The visible reply |
| `input_tokens` | Prompt tokens reported by the provider |
| `output_tokens` | Completion tokens reported by the provider |
| `latency_ms` | Wall-clock time of the call |
| `model` | Model id that answered |
| `finish_reason` | Why the reply stopped, including `length` when the cap cuts it |

A timeout raises `ModelTimeout`. Any other provider or payload failure raises `ModelError`. Callers do not receive `httpx.Response`, an Ollama payload, or any other provider type.

A prompt file and a model id are one release. `load_release` returns `prompt_id`, `prompt_sha256` of the file bytes, and `model`. Every `complete` call that is given a release prints one line with those three fields before the request. The call uses the release's model id. A caller-supplied model id that disagrees with the release is `ModelError`.

## Consequences

Easier:

- A log line is enough to recover the prompt file bytes and the model.
- Changing a word in `prompts/opsdesk_v1.md` changes the hash with no Python edit.
- Provider swaps stay inside `model.py`.

What we watch:

- A call that bypasses `release` has no prompt hash in the log. Order and prompt scripts pass the release.
- Hashing a trimmed or rewritten copy of the file would name different bytes from the ones on disk. `load_release` hashes the raw file.
- `SchemaError` from `OrderAnswer` remains the failure for a bad schema. The model client does not turn that into a plain string.
