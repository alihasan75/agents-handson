# Cost log

Append one row after every lesson that calls a model. L00 does not call a model.

| date | lesson | model | calls | tokens | USD | note |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-26 | setup | gemma4:e4b | 1 | 25 | 0 | Local Ollama warmup. Reply was `pong`. |
| 2026-11-26 | L02 | gemma4:e4b | 2 | 36 | 0 | Two measured calls. Each was `pong`, 16 input tokens, 2 output tokens. |
| 2026-11-26 | L03 | gemma4:e4b | 33 | 6112 | 0 | Probe, cap-24 series, cap-80 series, and the final knob_check.py run. Local model, USD 0. |
| 2026-11-26 | L04 | gemma4:e4b | 2 | 349 | 0 | System prompt with a real order blurb, then with no order data. Temperature 0. |
| 2026-11-26 | L05 | gemma4:e4b | 2 | 935 | 0 | One valid OrderAnswer, then one repair of status on_the_truck. Temperature 0. |
| 2026-11-26 | L06 | gemma4:e4b | 6 | 2431 | 0 | v1 and v1b on a clear order, a missing id, and an id absent from the text. Temperature 0. |
| 2026-11-27 | L07 | gemma4:e4b | 2 | 456 | 0 | Two pong calls. The second prompt changed customer to customers and the sha256 changed. |
| 2026-11-27 | L08 | gemma4:e4b | 2 | 262 | 0 | add(17, 25) then the final text. Two earlier diagnostic calls were not metered. |
| 2026-11-30 | L09 | gemma4:e4b | 22 | 4725 | 0 | Save, resume, drop the tool result, then compare a stored result of 100. |
