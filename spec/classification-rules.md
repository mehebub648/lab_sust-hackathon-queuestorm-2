# Classification & Evidence Rules (authoritative)

Both stacks implement this file. The rules are **deterministic**. The optional LLM
only polishes wording — it never sets enums or overrides the verdict / transaction id.

The pipeline runs in this order:

```
validate -> detect language -> extract signals -> detect case_type
-> match transaction -> evidence_verdict -> severity -> department
-> human_review_required -> draft reply -> safety filter -> respond
```

## 1. Signal extraction (from `complaint`)

- **Bangla digits** (`০–৯`) are normalized to ASCII before parsing.
- **Amounts**: standalone numbers of 2–7 digits (commas stripped). Numbers that are
  part of a phone number (≥10 digits) or a `TXN-...` id are ignored.
- **Transaction id**: `TXN-?<digits>` quoted by the customer.
- **Time hints**: keyword list (`this morning`, `yesterday`, `আজ সকালে`, ...). Used only
  as a tie-breaker, never as the sole matcher.
- **Intent keywords**: drive `case_type` (see §2).

## 2. case_type detection (first match wins, in this priority order)

1. `phishing_or_social_engineering` — mentions OTP / PIN / password / CVV / verification
   code (or `ওটিপি`/`পিন`/`পাসওয়ার্ড`), or a suspicious caller asking for them.
2. `duplicate_payment` — "twice", "two times", "double", "duplicate", "charged twice",
   `দুইবার`.
3. `payment_failed` — "failed", "did not go through", "unsuccessful", "ফেল"/"ব্যর্থ"
   (and **not** a duplicate).
4. `agent_cash_in_issue` — "cash in" / "cash-in" / agent deposit not reflected /
   `ক্যাশ ইন`.
5. `merchant_settlement_delay` — "settlement", "payout", "not settled", `সেটেলমেন্ট`.
6. `wrong_transfer` — "wrong number/transfer/recipient/person/account", "sent ... wrong",
   `ভুল নম্বরে`.
7. `refund_request` — "refund", "money back", "changed my mind", "cancel", `ফেরত`.
8. `other` — none of the above (vague complaints).

> Note: bare "wrong" is **not** enough (e.g. "something is wrong with my money" → `other`).

## 3. Transaction matching → `relevant_transaction_id`

1. If `transaction_history` is empty → `null`.
2. If the complaint quotes a `transaction_id` present in history → that id.
3. **Duplicate path**: if `case_type == duplicate_payment`, find a group of ≥2
   transactions sharing amount + counterparty + type within ~120s; return the **later**
   (second) one. Prefer the group matching a complaint amount.
4. Otherwise filter history by an extracted amount; then narrow by the transaction type
   implied by `case_type` (transfer/payment/cash_in/settlement). If type-narrowing empties
   the set, keep the amount candidates.
5. If **no amount and no quoted id** were extracted (vague complaint) → `null`.
6. After filtering:
   - exactly 1 candidate → that transaction.
   - >1 candidates **all to the same counterparty** → "established recipient": return the
     latest (used by the inconsistent wrong-transfer path).
   - >1 candidates to **different** counterparties → ambiguous, do not guess → `null`.

## 4. `evidence_verdict`

- `null` relevant transaction → `insufficient_data`.
- `wrong_transfer` whose matched counterparty appears in ≥2 history transfers
  (established recipient) → `inconsistent`.
- Otherwise, a matched transaction → `consistent`.

## 5. `severity`

| case_type | severity |
|---|---|
| `phishing_or_social_engineering` | `critical` |
| `wrong_transfer` (matched, consistent) | `high` |
| `wrong_transfer` (inconsistent) | `medium` |
| `wrong_transfer` (ambiguous, null) | `medium` |
| `payment_failed` | `high` |
| `duplicate_payment` | `high` |
| `agent_cash_in_issue` | `high` |
| `merchant_settlement_delay` | `medium` |
| `refund_request` (change of mind) | `low` |
| `refund_request` (contested) | `medium` |
| `other` | `low` |

If any extracted amount ≥ 100000 BDT, bump one band (capped at `critical`).

## 6. `department`

| case_type | department |
|---|---|
| `phishing_or_social_engineering` | `fraud_risk` |
| `wrong_transfer` | `dispute_resolution` |
| `payment_failed` | `payments_ops` |
| `duplicate_payment` | `payments_ops` |
| `merchant_settlement_delay` | `merchant_operations` |
| `agent_cash_in_issue` | `agent_operations` |
| `refund_request` (change of mind/low) | `customer_support` |
| `refund_request` (contested) | `dispute_resolution` |
| `other` | `customer_support` |

## 7. `human_review_required`

`true` when: phishing; any matched wrong_transfer (consistent or inconsistent);
duplicate_payment; agent_cash_in_issue; contested refund; evidence `inconsistent`;
or any extracted amount ≥ 100000.

`false` for: vague/`other`; ambiguous multi-match wrong_transfer (we are only asking a
clarifying question); payment_failed; merchant_settlement_delay; change-of-mind refund.

## 8. Reference behaviour table (the 10 public cases)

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
