"""Regression tests mirroring node-service/test/regression.test.js.

Covers evidence/classification hardening not exercised by the public sample pack
(see IMPROVEMENT_PLAN_1.md P0/P1 items)."""
from app.pipeline import analyze
from app.classify import detect_case_type
from app.evidence import extract_signals


def test_transfer_not_received_classifies_wrong_transfer():
    phrasings = [
        "I sent 1000 to my brother yesterday but he says he didn't get it. Please check.",
        "I sent 1000 to my brother yesterday but he says he didn’t get it.",  # curly apostrophe
        "I transferred 500 to my friend but he did not receive it",
        "sent 2000 to my sister but it never reached her account",
    ]
    for c in phrasings:
        assert detect_case_type(extract_signals(c)) == "wrong_transfer", c


def test_decimal_amount_matches_decimal_history():
    out = analyze({
        "ticket_id": "DEC-1",
        "complaint": "I paid 99.50 and it failed but money was deducted.",
        "transaction_history": [
            {"transaction_id": "TXN-D1", "timestamp": "2026-04-14T10:00:00Z", "type": "payment", "amount": 99.5, "counterparty": "M", "status": "failed"},
        ],
    })
    assert out["relevant_transaction_id"] == "TXN-D1"
    assert out["case_type"] == "payment_failed"


def test_three_identical_charges_point_at_second():
    out = analyze({
        "ticket_id": "DUP-3",
        "complaint": "I was charged twice for 850.",
        "transaction_history": [
            {"transaction_id": "TXN-A", "timestamp": "2026-04-14T08:15:30Z", "type": "payment", "amount": 850, "counterparty": "BILLER", "status": "completed"},
            {"transaction_id": "TXN-B", "timestamp": "2026-04-14T08:15:40Z", "type": "payment", "amount": 850, "counterparty": "BILLER", "status": "completed"},
            {"transaction_id": "TXN-C", "timestamp": "2026-04-14T08:15:50Z", "type": "payment", "amount": 850, "counterparty": "BILLER", "status": "completed"},
        ],
    })
    assert out["case_type"] == "duplicate_payment"
    assert out["relevant_transaction_id"] == "TXN-B"


def test_two_identical_charges_point_at_second():
    out = analyze({
        "ticket_id": "DUP-2",
        "complaint": "I paid my bill once but was charged twice for 850.",
        "transaction_history": [
            {"transaction_id": "TXN-1", "timestamp": "2026-04-14T08:15:30Z", "type": "payment", "amount": 850, "counterparty": "BILLER", "status": "completed"},
            {"transaction_id": "TXN-2", "timestamp": "2026-04-14T08:15:42Z", "type": "payment", "amount": 850, "counterparty": "BILLER", "status": "completed"},
        ],
    })
    assert out["relevant_transaction_id"] == "TXN-2"
