import json
import os

from app.pipeline import analyze
from app.safety import sanitize_text

HERE = os.path.dirname(__file__)
SAMPLES = os.path.join(HERE, "..", "..", "samples", "sample_cases.json")

with open(SAMPLES, "r", encoding="utf-8") as fh:
    _data = json.load(fh)
# Accept both the official pack shape ({ "_meta", "cases": [...] }) and a bare list.
CASES = _data if isinstance(_data, list) else _data["cases"]

SEV_BAND = {"low": 0, "medium": 1, "high": 2, "critical": 3}


def test_sample_reconciliation():
    for sample in CASES:
        exp = sample["expected_output"]
        out = analyze(sample["input"])
        assert out["ticket_id"] == exp["ticket_id"]
        assert out["relevant_transaction_id"] == exp["relevant_transaction_id"], exp["ticket_id"]
        assert out["evidence_verdict"] == exp["evidence_verdict"], exp["ticket_id"]
        assert out["case_type"] == exp["case_type"], exp["ticket_id"]
        assert out["department"] == exp["department"], exp["ticket_id"]
        assert out["human_review_required"] == exp["human_review_required"], exp["ticket_id"]
        assert abs(SEV_BAND[out["severity"]] - SEV_BAND[exp["severity"]]) <= 1, exp["ticket_id"]

        lang = "bn" if out["case_type"] == "agent_cash_in_issue" else "en"
        re = sanitize_text(out["customer_reply"], lang)
        assert "credential_request" not in re["violations"], exp["ticket_id"]
        assert "financial_promise" not in re["violations"], exp["ticket_id"]


def test_bangla_reply_language():
    bn = next(s for s in CASES if s["input"].get("language") == "bn")
    out = analyze(bn["input"])
    assert any("ঀ" <= ch <= "৿" for ch in out["customer_reply"])


def test_nudge_present_except_settlement():
    for sample in CASES:
        out = analyze(sample["input"])
        if out["case_type"] == "merchant_settlement_delay":
            continue
        assert any(tok in out["customer_reply"] for tok in ("PIN", "OTP", "পিন", "ওটিপি")), out["ticket_id"]
