"""case_type detection + classification (mirrors node-service/core/classify.js)."""
import re

CASE_PATTERNS = [
    ("phishing_or_social_engineering", re.compile(
        r"\b(otp|o\.t\.p|one[- ]?time[- ]?password|pin\b|cvv|verification code|security code|password)\b"
        r"|ওটিপি|পিন|পাসওয়ার্ড|(asked|asking|ask).{0,20}(code|otp|pin|password)"
        r"|claiming to be|pretend(ing)? to be|suspicious (call|sms|message|link)", re.I)),
    ("duplicate_payment", re.compile(
        r"\b(twice|two times|double( charge| paid| deduct)|duplicate|charged twice|deducted twice|paid twice)\b"
        r"|দুইবার|দুবার", re.I)),
    ("agent_cash_in_issue", re.compile(
        r"\bcash[- ]?in\b|cash in|agent.{0,20}(deposit|cash)|ক্যাশ[- ]?ইন|ক্যাশইন", re.I)),
    ("merchant_settlement_delay", re.compile(
        r"\bsettlement\b|\bsettle\b|payout|not settled|সেটেলমেন্ট", re.I)),
    ("payment_failed", re.compile(
        r"\b(failed|fail|unsuccessful|declined)\b|did ?n['o]t (go through|complete)|ফেল|ব্যর্থ", re.I)),
    ("wrong_transfer", re.compile(
        r"wrong (number|transfer|recipient|person|account|payee)|sent.{0,30}wrong|transfer.{0,20}wrong"
        r"|ভুল (নম্বর|নাম্বার|নম্বরে|ট্রান্সফার|মানুষ)|wrong person"
        r"|\b(sent|send|transfer(?:red)?|pathai|pathaisi|পাঠ)\b[^.?!]{0,80}\b(did ?n['o]?t|didn['o]?t|do ?n['o]?t|has ?n['o]?t|have ?n['o]?t|never|not)\b[^.?!]{0,25}\b(get|got|getting|receive[d]?|reach(?:ed)?|arrive[d]?)\b"
        r"|\b(sent|send|transfer(?:red)?|pathai|pathaisi|পাঠ)\b[^.?!]{0,80}(pai ?nai|paini|পায়নি|পাইনি|পাইনাই)", re.I)),
    ("refund_request", re.compile(
        r"\brefund|money back|changed my mind|change of mind|cancel( my| the)?|ফেরত|রিফান্ড", re.I)),
]

_CHANGE_OF_MIND = re.compile(
    r"changed my mind|change of mind|don['o]t want|no longer (want|need)|by mistake i ordered", re.I)

_SEV_ORDER = ["low", "medium", "high", "critical"]


def detect_case_type(signals):
    text = signals["lower"]
    for case_type, rx in CASE_PATTERNS:
        if rx.search(text):
            return case_type
    return "other"


def is_change_of_mind(signals):
    return bool(_CHANGE_OF_MIND.search(signals["lower"]))


def _bump(sev):
    i = _SEV_ORDER.index(sev)
    return _SEV_ORDER[min(i + 1, len(_SEV_ORDER) - 1)]


def _big_amount(signals):
    return any(a >= 100000 for a in signals["amounts"])


def classify(case_type, evidence, signals):
    matched = evidence["relevantTransactionId"] is not None
    inconsistent = evidence["evidenceVerdict"] == "inconsistent"
    change_of_mind = case_type == "refund_request" and is_change_of_mind(signals)

    if case_type == "phishing_or_social_engineering":
        severity, department, human = "critical", "fraud_risk", True
    elif case_type == "wrong_transfer":
        severity = ("medium" if inconsistent else "high") if matched else "medium"
        department, human = "dispute_resolution", matched
    elif case_type == "payment_failed":
        severity, department, human = "high", "payments_ops", False
    elif case_type == "duplicate_payment":
        severity, department, human = "high", "payments_ops", True
    elif case_type == "agent_cash_in_issue":
        severity, department, human = "high", "agent_operations", True
    elif case_type == "merchant_settlement_delay":
        severity, department, human = "medium", "merchant_operations", False
    elif case_type == "refund_request":
        if change_of_mind:
            severity, department, human = "low", "customer_support", False
        else:
            severity, department, human = "medium", "dispute_resolution", True
    else:
        severity, department, human = "low", "customer_support", False

    if _big_amount(signals) and case_type != "phishing_or_social_engineering":
        severity = _bump(severity)
        human = True
    if inconsistent:
        human = True

    return {
        "case_type": case_type,
        "severity": severity,
        "department": department,
        "human_review_required": human,
        "change_of_mind": change_of_mind,
    }
