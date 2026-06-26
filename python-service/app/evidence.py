"""Signal extraction + transaction matching (mirrors node-service/core/evidence.js)."""
import re
from datetime import datetime, timezone

from .lang import normalize_digits

TIME_HINTS = [
    "this morning", "this afternoon", "this evening", "tonight", "yesterday", "today",
    "last night", "just now", "আজ", "গতকাল", "সকালে", "দুপুরে", "বিকেলে", "রাতে",
]

_ID_RE = re.compile(r"\bTXN[-\s]?(\d+)\b", re.I)
_TXN_STRIP_RE = re.compile(r"\bTXN[-\s]?\d+\b", re.I)
_PHONE_RE = re.compile(r"[+]?\d[\d\s-]{8,}\d")
# 2-7 digit integers or comma-grouped numbers, each with an optional 1-2 digit
# decimal part (e.g. "99.50", "1,200.5").
_NUM_RE = re.compile(r"\b(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{2,7}(?:\.\d{1,2})?)\b")

TYPE_FOR_CASE = {
    "wrong_transfer": ["transfer"],
    "payment_failed": ["payment"],
    "refund_request": ["payment", "refund"],
    "duplicate_payment": ["payment"],
    "merchant_settlement_delay": ["settlement"],
    "agent_cash_in_issue": ["cash_in"],
}


def extract_signals(complaint):
    raw = complaint or ""
    # Normalize Bangla digits and fold curly apostrophes to a straight ' so that
    # contraction patterns ("didn't", "don't") match regardless of quote style.
    norm = normalize_digits(raw).replace("‘", "'").replace("’", "'").replace("‛", "'")
    lower = norm.lower()

    txn_id = None
    m = _ID_RE.search(norm)
    if m:
        txn_id = "TXN-" + m.group(1)

    cleaned = _PHONE_RE.sub(" ", _TXN_STRIP_RE.sub(" ", norm))
    amounts = []
    for mt in _NUM_RE.finditer(cleaned):
        val = float(mt.group(1).replace(",", ""))
        n = int(val) if val.is_integer() else val
        if n >= 10:
            amounts.append(n)

    time_hints = [h for h in TIME_HINTS if h in lower]
    return {"txnId": txn_id, "amounts": amounts, "timeHints": time_hints, "lower": lower, "norm": norm}


def _ts_millis(t):
    if not t:
        return None
    try:
        s = t.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp() * 1000.0
    except Exception:
        return None


def _find_duplicate_group(history, signals):
    by_key = {}
    for t in history:
        key = "%s|%s|%s" % (t.get("amount"), t.get("counterparty") or "", t.get("type"))
        by_key.setdefault(key, []).append(t)

    best = None
    for group in by_key.values():
        if len(group) < 2:
            continue
        sorted_g = sorted(group, key=lambda x: _ts_millis(x.get("timestamp")) or 0)
        close = True
        for i in range(1, len(sorted_g)):
            a = _ts_millis(sorted_g[i - 1].get("timestamp"))
            b = _ts_millis(sorted_g[i].get("timestamp"))
            if a is not None and b is not None and abs(b - a) > 120000:
                close = False
        if not close:
            continue
        amt = sorted_g[0].get("amount")
        preferred = (len(signals["amounts"]) == 0) or (amt in signals["amounts"])
        if best is None or (preferred and not best["preferred"]):
            best = {"group": sorted_g, "preferred": preferred}
    return best["group"] if best else None


def _verdict_for(txn, history, case_type):
    established = False
    if case_type == "wrong_transfer":
        cp = txn.get("counterparty") or ""
        priors = [t for t in history if t.get("type") == "transfer" and (t.get("counterparty") or "") == cp and cp != ""]
        if len(priors) >= 2:
            established = True
    return {
        "relevantTransactionId": txn.get("transaction_id"),
        "evidenceVerdict": "inconsistent" if established else "consistent",
        "established": established,
    }


def match_transaction(history, signals, case_type):
    hist = [t for t in (history or []) if isinstance(t, dict)]
    if not hist:
        return {"relevantTransactionId": None, "evidenceVerdict": "insufficient_data", "established": False}

    if signals["txnId"]:
        for t in hist:
            if str(t.get("transaction_id", "")).upper() == signals["txnId"].upper():
                return _verdict_for(t, hist, case_type)

    if case_type == "duplicate_payment":
        group = _find_duplicate_group(hist, signals)
        if group and len(group) >= 2:
            # Second identical charge (suspected duplicate), not the last — handles
            # three or more identical charges correctly.
            second = group[1]
            return {"relevantTransactionId": second.get("transaction_id"), "evidenceVerdict": "consistent", "established": False}

    if not signals["amounts"]:
        return {"relevantTransactionId": None, "evidenceVerdict": "insufficient_data", "established": False}

    candidates = [t for t in hist if t.get("amount") in signals["amounts"]]

    want = TYPE_FOR_CASE.get(case_type)
    if want:
        narrowed = [t for t in candidates if t.get("type") in want]
        if narrowed:
            candidates = narrowed

    if not candidates:
        return {"relevantTransactionId": None, "evidenceVerdict": "insufficient_data", "established": False}
    if len(candidates) == 1:
        return _verdict_for(candidates[0], hist, case_type)

    counterparties = {t.get("counterparty") or "" for t in candidates}
    if len(counterparties) == 1 and (candidates[0].get("counterparty") or "") != "":
        latest = sorted(candidates, key=lambda x: _ts_millis(x.get("timestamp")) or 0)[-1]
        return _verdict_for(latest, hist, case_type)

    return {"relevantTransactionId": None, "evidenceVerdict": "insufficient_data", "established": False}
