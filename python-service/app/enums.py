"""Enum values. spec/enums.json is authoritative; we load it with a fallback so the
service never fails to boot if the path differs in a packaged image."""
import json
import os

FALLBACK = {
    "language": ["en", "bn", "mixed"],
    "channel": ["in_app_chat", "call_center", "email", "merchant_portal", "field_agent"],
    "user_type": ["customer", "merchant", "agent", "unknown"],
    "transaction_type": ["transfer", "payment", "cash_in", "cash_out", "settlement", "refund"],
    "transaction_status": ["completed", "failed", "pending", "reversed"],
    "evidence_verdict": ["consistent", "inconsistent", "insufficient_data"],
    "case_type": [
        "wrong_transfer", "payment_failed", "refund_request", "duplicate_payment",
        "merchant_settlement_delay", "agent_cash_in_issue", "phishing_or_social_engineering", "other",
    ],
    "severity": ["low", "medium", "high", "critical"],
    "department": [
        "customer_support", "dispute_resolution", "payments_ops",
        "merchant_operations", "agent_operations", "fraud_risk",
    ],
}


def _load():
    spec = os.path.join(os.path.dirname(__file__), "..", "..", "spec", "enums.json")
    try:
        with open(spec, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return FALLBACK


ENUMS = _load()
