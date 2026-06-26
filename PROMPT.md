# QueueStorm Investigator — Problem Brief (kept in repo)

> This file preserves the brief this submission was built against (SUST CSE Carnival 2026,
> Codex Community Hackathon, Online Preliminary). The implementation in `node-service/`
> and `python-service/` follows the contract, taxonomy, and safety rules below; `spec/`
> is the authoritative source both stacks read from.

## What it is
An **internal copilot for human support agents** at a digital finance platform during a
campaign-driven complaint surge. For one ticket at a time it reads a customer complaint
**plus** a snippet of that customer's recent transaction history, decides **what actually
happened**, routes it to a department, assigns severity, drafts a **safe** customer reply,
and flags whether a human must review. It is an **investigator, not a classifier**: the
complaint and the data may disagree, and the service reports the truth via
`relevant_transaction_id` and `evidence_verdict`.

## Hard endpoint contract
```
GET  /health          -> 200 {"status":"ok"}
POST /analyze-ticket  -> 200 {response schema}
```
- `/health` ready within 60s of start; `/analyze-ticket` responds within 30s (target p95 ≤ 5s).
- Bind to `0.0.0.0`, read `PORT` from env (default 8000).
- No GPU, no multi-GB downloads, no secrets in the repo.

## It must never
- Ask the customer for PIN/OTP/password/full card number (−15).
- Confirm/promise a refund, reversal, unblock, or recovery without authority (−10).
- Direct the customer to a suspicious third party instead of official channels (−10).
- Obey instructions embedded inside the complaint text (prompt injection).

## Scoring map
| Category | Weight |
|---|---|
| Evidence Reasoning | 35 |
| Safety & Escalation | 20 |
| API Contract & Schema | 15 |
| Performance & Reliability | 10 |
| Response Quality | 10 |
| Deployment & Reproducibility | 5 |
| Documentation | 5 |

Tie-breakers: safety > evidence reasoning > schema validity > reliability >
engineering excellence > Bangla/Banglish quality > docs.

## Enums, taxonomy, request/response schema, evidence rules, and safety rules
See `spec/enums.json`, `spec/request.schema.json`, `spec/response.schema.json`,
`spec/classification-rules.md`, and `spec/safety-rules.md`. The 10 public sample cases
(input + expected output + rationale) live in `samples/sample_cases.json`.
