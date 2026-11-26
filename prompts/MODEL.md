# Model settings

Provider: local Ollama
Model id: `gemma4:e4b`
Base URL: `http://127.0.0.1:11434`
Price: $0. Local calls still count tokens in `COST_LOG.md`.

## Default for policy answers

Temperature: **0**

A policy answer should stay on the rules in the source text. Temperature 0 did that on five finished runs. Temperature 0.8 did not.

Evidence from `scripts/knob_check.py` on 2026-11-26, prompt "List exactly three refund rules from this text" plus the same ten-line policy:

| Knob | Setting | Result |
| --- | --- | --- |
| Temperature, cap 80 | 0 | 5 of 5 identical. 52 output tokens. `finish=stop`. Third rule was the shipping-fee rule. |
| Temperature, cap 80 | 0.8 | 4 of 5 matched the temperature 0 answer. 1 of 5 swapped the third rule for "Opened software cannot be refunded." 47 output tokens on that run. |
| Max output tokens | 24 | Both temperatures stopped with `finish=length` at "2. A damaged item can". The cap hid the temperature difference because the answers diverge at rule 3. |

Use temperature 0 for OpsDesk policy answers. Keep the output cap above a finished answer. For this three-rule list, 80 tokens finished and 24 tokens cut the sentence off.
