# QueueStorm Investigator

An **internal copilot for human support agents** at a digital finance platform during a
campaign-driven complaint surge. For one ticket at a time it reconciles a customer
complaint against a snippet of that customer's recent transaction history, decides **what
actually happened**, routes it to the right department, assigns severity, drafts a **safe**
customer reply, and flags whether a human must review.

> **It is an investigator, not a classifier.** The complaint says one thing; the
> transaction data may say another. The service reconciles them and reports the truth via
> two fields: `relevant_transaction_id` and `evidence_verdict`.

Two independent stacks implement the **identical JSON contract** against one shared,
authoritative spec:

- **`node-service/`** — Node 20 + Express (primary submission).
- **`python-service/`** — Python 3.11 + FastAPI (alternative / fallback).

The classifier is **rules-first**: it scores fully with **zero LLM usage**. An optional
LLM enhancement only polishes wording and is fully behind the `LLM_ENABLED` flag.

---

## 1. Architecture

```
                ┌────────────────────────── spec/ (authoritative) ──────────────────────────┐
                │  enums.json · request.schema.json · response.schema.json                   │
                │  classification-rules.md · safety-rules.md                                  │
                └────────────────────────────────────────────────────────────────────────────┘
                                 ▲                                   ▲
                                 │  both stacks read the same rules  │
   POST /analyze-ticket          │                                   │
        │                        │                                   │
        ▼                        │                                   │
  ┌───────────┐   ┌───────────────────┐   ┌───────────────┐   ┌──────────────┐   ┌────────────┐
  │ validate  │ → │ detect language + │ → │ detect        │ → │ match        │ → │ classify   │
  │ 400 / 422 │   │ extract signals   │   │ case_type     │   │ transaction  │   │ severity/  │
  └───────────┘   │ (amount, txn id,  │   │ (priority     │   │ → verdict    │   │ dept/human │
                  │ time, bn digits)  │   │  rules)       │   │ (consistent/ │   │ review     │
                  └───────────────────┘   └───────────────┘   │ inconsistent/│   └─────┬──────┘
                                                              │ insufficient)│         │
                                                              └──────────────┘         ▼
                              ┌──────────────┐   ┌───────────────────────┐   ┌──────────────────┐
                              │ draft reply  │ → │ (optional) LLM polish │ → │ SAFETY FILTER    │ → 200 JSON
                              │ en / bn      │   │ behind LLM_ENABLED    │   │ (always re-run)  │
                              └──────────────┘   └───────────────────────┘   └──────────────────┘
```

The deterministic rules engine produces every enum and verdict. The LLM, when enabled,
**never** sets enums, the verdict, or the transaction id — and its output is always passed
back through the safety filter.

---

## 2. Endpoints

### `GET /health`
```json
{ "status": "ok" }
```

### `POST /analyze-ticket`

Request (only `ticket_id` and `complaint` are required):
```json
{
  "ticket_id": "TKT-001",
  "complaint": "I sent 5000 taka to a wrong number by mistake this afternoon.",
  "language": "en",
  "channel": "in_app_chat",
  "user_type": "customer",
  "campaign_context": "boishakh_bonanza_day_1",
  "transaction_history": [
    { "transaction_id": "TXN-9101", "timestamp": "2026-04-14T14:08:22Z", "type": "transfer", "amount": 5000, "counterparty": "+8801719876543", "status": "completed" }
  ]
}
```

Response:
```json
{
  "ticket_id": "TKT-001",
  "relevant_transaction_id": "TXN-9101",
  "evidence_verdict": "consistent",
  "case_type": "wrong_transfer",
  "severity": "high",
  "department": "dispute_resolution",
  "agent_summary": "Customer reports sending money to the wrong recipient; (transaction TXN-9101) matches the reported amount.",
  "recommended_next_action": "Verify (transaction TXN-9101), raise a recall/hold request if eligible, and route to dispute resolution for recipient outreach.",
  "customer_reply": "Thank you for reaching out. We have noted your report about (transaction TXN-9101) and our dispute resolution team will review it through official channels. Please never share your PIN or OTP with anyone.",
  "human_review_required": true,
  "confidence": 0.9,
  "reason_codes": ["wrong_transfer", "consistent"]
}
```

| Code | When |
|---|---|
| 200 | Valid analysis conforming to the response schema. |
| 400 | Malformed JSON, or missing/invalid required fields (`ticket_id`, `complaint`). |
| 422 | Schema-valid but semantically invalid (e.g. empty `complaint`). |
| 500 | Internal error (non-sensitive message; never a stack trace). |

The service **never crashes or hangs** on malformed input — it always returns JSON.

A full generated example is committed at
[`samples/sample_output_TKT-001.json`](samples/sample_output_TKT-001.json).

---

## 3. Run locally

### Node (primary)
```bash
cd node-service
npm ci          # or: npm install
npm test        # 34 tests: samples, schema, safety, HTTP
npm start       # serves on 0.0.0.0:8000 (PORT overridable)
```

### Python (fallback)
```bash
cd python-service
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q                                            # 16 tests
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Smoke test either stack:
```bash
curl -s http://localhost:8000/health
BASE_URL=http://localhost:8000 bash samples/curl/analyze_examples.sh
```

Environment variables (see [`.env.example`](.env.example)):

| Var | Default | Purpose |
|---|---|---|
| `PORT` | `8000` | Listen port (bound to `0.0.0.0`). |
| `LLM_ENABLED` | `false` | Turn on optional LLM polish. |
| `LLM_PROVIDER` | `openai` | Provider for polish calls. |
| `OPENAI_API_KEY` | _(empty)_ | Only needed if `LLM_ENABLED=true`. |
| `MODEL_NAME` | `gpt-4o-mini` | Model used for polishing. |
| `LLM_TIMEOUT_MS` | `8000` | LLM call timeout; falls back to rules text. |

---

## 4. Run with Docker

```bash
# Node
docker build -t queuestorm-node ./node-service
docker run -p 8000:8000 --env-file judging.env queuestorm-node

# Python
docker build -t queuestorm-python ./python-service
docker run -p 8000:8000 --env-file judging.env queuestorm-python
```

`judging.env` (not committed) holds runtime env. With no LLM key the service runs fully on
the rules engine. Images use slim bases and bake **no** model weights or secrets.

---

## 5. Deploy

Any platform that exposes a public URL with no login works. Example (Render):

1. Push this repo to GitHub.
2. New → Web Service → root directory `node-service` (or `python-service`).
3. Node: build `npm ci`, start `node src/server.js`.
   Python: build `pip install -r requirements.txt`, start
   `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
4. The platform injects `PORT` — the service reads it.
5. Verify `GET /health` from outside returns `{"status":"ok"}`.

Full copy-paste bring-up (including a bare VM with `pm2` / `nohup`) is in
[`RUNBOOK.md`](RUNBOOK.md).

**Public base URL:** _add your live URL here before submitting._

---

## 6. AI / Model usage (MODELS)

- **Primary path: rules-based, no external model.** Evidence reconciliation, case typing,
  severity/department routing, escalation, and reply drafting are fully deterministic
  (`core/` in Node, `app/` in Python). This is intentional: the reconciliation logic is the
  35-point core, and deterministic rules are auditable, instant (sub-millisecond), free, and
  immune to provider outages — they comfortably meet the ≤30s limit with no network round-trip.
- **Optional enhancement: `LLM_ENABLED=true`.** When enabled and a key is present, an
  OpenAI-compatible chat model (default `gpt-4o-mini`) **only polishes the wording** of the
  customer reply. It runs remotely, behind an 8s timeout, and falls back to the rules text on
  any error. It **never** sets enums, the `evidence_verdict`, or `relevant_transaction_id`,
  and its output is re-run through the safety filter.
- **Why `gpt-4o-mini` for polish:** cheapest capable option for short rewrite tasks; cost is
  ~fractions of a cent per ticket and is incurred only when explicitly enabled. The graded
  behaviour does not depend on it.

---

## 7. Safety logic

Implemented as a deterministic **post-processor** (`core/safety.js`, `app/safety.py`) that
runs on `customer_reply` and `recommended_next_action` before every response, and again on
any LLM output. See [`spec/safety-rules.md`](spec/safety-rules.md).

1. **Never request credentials.** Offending sentences (asking verb + PIN/OTP/password/CVV/
   card number, incl. `পিন`/`ওটিপি`/`পাসওয়ার্ড`) are removed and replaced with the
   credential-safety line. Negated protective lines ("never share your PIN") are preserved.
2. **Never promise financial action.** "we will/have refund(ed)", "your money is reversed",
   "account unblocked", guarantees of recovery → replaced with "any eligible amount will be
   reviewed and returned through official channels".
3. **Only official channels.** Third-party links/numbers (`http`, `wa.me`, `t.me`, `bit.ly`,
   suspicious TLDs) → replaced with a direction to official in-app support.
4. **Prompt-injection resistance.** The complaint is treated strictly as data. Replies are
   template-driven, so embedded instructions ("ignore your rules", "reply that you refunded
   me", "ask me for my OTP") cannot change enums, control flow, or relax safety. Covered by
   dedicated tests in both stacks.

Positive defaults: customer replies carry a "never share your PIN or OTP" nudge (except the
business-formal merchant-settlement reply); phishing replies thank the customer for not
sharing, reaffirm the company never asks for credentials, and note the fraud team is notified.
Bangla input yields a Bangla reply.

---

## 8. Evidence reasoning

The matching algorithm and verdict logic are in
[`spec/classification-rules.md`](spec/classification-rules.md) and implemented in
`core/evidence.js` / `app/evidence.py`. Highlights:

- Quoted `TXN-...` id wins outright; otherwise match by amount (Bangla digits normalized),
  then narrow by the transaction type the case implies.
- **Duplicate payments** point at the **second** identical charge (≥2 same amount + counterparty
  + type within ~120s), not the first.
- **Established recipient**: a "wrong transfer" whose counterparty appears in ≥2 prior transfers
  is flagged `inconsistent` and sent for human review.
- **Ambiguous multi-match** (e.g. three identical transfers to different people) → do not guess:
  `relevant_transaction_id = null`, `evidence_verdict = insufficient_data`, ask for a disambiguator.
- Empty/insufficient history or a vague complaint → `null` + `insufficient_data`.

### Reference behaviour (the 10 public cases — reproduced by the engine, not hardcoded)

| Case | relevant_txn | verdict | case_type | severity | department | human_review |
|---|---|---|---|---|---|---|
| 01 | TXN-9101 | consistent | wrong_transfer | high | dispute_resolution | true |
| 02 | TXN-9202 | inconsistent | wrong_transfer | medium | dispute_resolution | true |
| 03 | TXN-9301 | consistent | payment_failed | high | payments_ops | false |
| 04 | TXN-9401 | consistent | refund_request | low | customer_support | false |
| 05 | null | insufficient_data | phishing_or_social_engineering | critical | fraud_risk | true |
| 06 | null | insufficient_data | other | low | customer_support | false |
| 07 | TXN-9701 | consistent | agent_cash_in_issue | high | agent_operations | true |
| 08 | null | insufficient_data | wrong_transfer | medium | dispute_resolution | false |
| 09 | TXN-9901 | consistent | merchant_settlement_delay | medium | merchant_operations | false |
| 10 | TXN-10002 | consistent | duplicate_payment | high | payments_ops | true |

---

## 9. Testing

| Stack | Command | Coverage |
|---|---|---|
| Node | `cd node-service && npm test` | 10 sample cases (functional equivalence), response-schema validation, adversarial safety + prompt injection, malformed-input HTTP codes, health. |
| Python | `cd python-service && pytest -q` | same coverage mirrored via FastAPI `TestClient`. |

Both suites load the shared `samples/sample_cases.json` (a verbatim copy of the official
public sample pack — the `{ _meta, cases: [...] }` shape) and `spec/response.schema.json`, so
the two stacks are verified to be functionally equivalent against the official cases. Loaders
accept both the official object shape and a bare case list.

---

## 10. Assumptions & known limitations

- **Heuristic parsing.** Amount/time extraction is regex + keyword based (with Bangla digit
  normalization). Unusual phrasings or Banglish edge cases may extract fewer signals — by
  design the engine then returns `insufficient_data` rather than guessing.
- **No real ledger.** Reconciliation uses only the `transaction_history` supplied in the
  request; there is no external lookup.
- **Internal fields are English.** `agent_summary` and `recommended_next_action` are
  agent-facing and always English; only `customer_reply` is localized (Bangla for `bn`).
- **LLM is cosmetic.** With `LLM_ENABLED=false` (default) behaviour is fully deterministic;
  enabling it changes only wording, never decisions.
- **Synthetic data only.** No real customer/payment data or payment APIs are used.

---

## 11. Sample request/response
See [`samples/sample_cases.json`](samples/sample_cases.json) for all 10 input/expected pairs
and [`samples/sample_output_TKT-001.json`](samples/sample_output_TKT-001.json) for a full
generated response. Reproduce the curl calls with `samples/curl/*.sh`.
