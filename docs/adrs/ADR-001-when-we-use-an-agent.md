# ADR-001 When we use an agent

Status: accepted

## Context

OpsDesk has three tasks an operator will ask for:

1. Order status. "Where is order 1842?"
2. Refund proposal. "Refund order 1842."
3. Policy summary. "Summarize the refund policy."

Three components are available:

| Component | What it does |
| --- | --- |
| Single structured call | One model completion that must parse into a schema |
| Fixed workflow | Code runs a list of steps. A result may change a branch that is already written down |
| Agent loop | A model chooses the next tool, sees the result, and chooses again until a stop |

A tool result always changes the *data*. That alone does not justify an agent. An agent is justified only when the *next step* cannot be written down before the result arrives.

OpsDesk v1 has a small local order file and a small set of policy articles. The side effect that moves money or files a ticket is never executed by the model. A human approves it.

## Order status

Operator steps:

| Step | What the operator does | Class |
| --- | --- | --- |
| 1 | Read the request and take the order id. If it is missing, ask for it and stop | known-in-advance |
| 2 | Look the order up | known-in-advance |
| 3 | Say the status from that record, or say the order was not found | known-in-advance |

The words in step 3 depend on the lookup. The next action does not. There is no further tool. Missing id, not found, and found are three branches that can be written in code.

**Decision:** fixed workflow. Identify the id, look up the order, then one structured call to phrase the answer. No agent loop.

## Policy summary

Operator steps:

| Step | What the operator does | Class |
| --- | --- | --- |
| 1 | Read the question | known-in-advance |
| 2 | Open the policy article that matches the question | known-in-advance |
| 3 | Summarize only that article and point at it | known-in-advance |
| 4 | If no article matches, say so | known-in-advance |

Search is a known step, not a choice the model should invent. The summary is one generation over the retrieved text. An open loop would let the model keep searching or drift into a refund action the user did not ask for.

**Decision:** retrieval plus a single structured call. The call must cite chunk ids that the search step returned. No agent loop.

## Refund proposal

Operator steps:

| Step | What the operator does | Class |
| --- | --- | --- |
| 1 | Read the request and take the order id. If it is missing, ask and stop | known-in-advance |
| 2 | Look the order up: status, total, when it last changed | known-in-advance |
| 3 | Read the refund policy that fits that status | depends-on-result |
| 4 | Decide whether a refund is allowed and for how much | depends-on-result |
| 5 | Draft a proposal, or explain the denial | depends-on-result |
| 6 | Wait. A person approves before any refund is executed | known-in-advance |

Steps 3 through 5 depend on data. They do not require an open tool loop. The sequence is still fixed:

1. Require an order id.
2. Look up the order.
3. Retrieve the refund policy using the order status as the query.
4. One structured call returns eligibility, amount, reason, and citations.
5. Code rejects an amount above the order total, a missing citation, or a claim that contradicts the order record.
6. If eligible, store a proposal and stop in a wait state. If not eligible, return the denial. Nothing is executed here.

The human gate is the control for the side effect. A model choosing tools would not make that write safer.

**Decision:** fixed workflow with a human gate. Not an agent loop.

Promote this task to a bounded agent only if a later eval case shows the fixed sequence selects the wrong policy branch, and only for the step that failed. That promotion reopens this ADR. Until then, the model phrases a decision inside a schema. Code chooses the steps.

## Decision

| Task | Component | Why |
| --- | --- | --- |
| Order status | Fixed workflow | Lookup then phrase. The next step is known before the lookup returns |
| Policy summary | Retrieval, then one structured call | The article is fetched on purpose. The model does not pick further tools |
| Refund proposal | Fixed workflow with a human gate | Policy and amount interact, and code checks that interaction. A person approves any write |

No task in v1 uses an agent loop. One shared agent with every tool attached is rejected. Each task runs with only the steps and tools named above.

## Consequences

Easier:

- Order status and policy summary can be tested without tracing a free-form loop.
- A refund cannot run because the model sounded confident. Execution waits on an approval record.
- Cost stays to a known number of model calls per task: one phrasing call, after the reads.

What we watch:

- Refund denials and approvals that a reviewer says followed the wrong policy article. Those become eval cases. If they pile up, reopen the refund row and consider a bounded agent for policy selection only.
- Any implementation that lets the model call a write tool, skip the lookup, or answer a policy question without a retrieved source. That implementation contradicts this ADR.
- Scope creep that adds a task whose next step really is unknowable. That task needs its own row here before any loop is built.
