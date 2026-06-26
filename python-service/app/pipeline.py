"""Full ticket -> response flow (mirrors node-service/core/pipeline.js)."""
from .lang import detect_language
from .evidence import extract_signals, match_transaction
from .classify import detect_case_type, classify
from . import reply as reply_mod
from .safety import sanitize_text
from . import llm


def _confidence_for(evidence, case_type):
    if case_type == "phishing_or_social_engineering":
        return 0.9
    if evidence["evidenceVerdict"] == "insufficient_data":
        return 0.4
    if evidence["evidenceVerdict"] == "inconsistent":
        return 0.75
    return 0.9


def analyze(body):
    complaint = body.get("complaint")
    lang = detect_language(complaint, body.get("language"))

    signals = extract_signals(complaint)
    case_type = detect_case_type(signals)
    evidence = match_transaction(body.get("transaction_history") or [], signals, case_type)
    classification = classify(case_type, evidence, signals)

    drafted = reply_mod.build(case_type, evidence, classification, lang)

    customer_reply_text = drafted["customer_reply"]
    if llm.llm_enabled():
        polished = llm.polish(drafted["customer_reply"], lang, case_type)
        if polished:
            customer_reply_text = polished

    safe_reply = sanitize_text(customer_reply_text, lang)
    safe_action = sanitize_text(drafted["recommended_next_action"], lang)

    reason_codes = [case_type, evidence["evidenceVerdict"]]
    if evidence["established"]:
        reason_codes.append("established_recipient")
    for v in safe_reply["violations"]:
        reason_codes.append("safety:" + v)

    return {
        "ticket_id": body.get("ticket_id"),
        "relevant_transaction_id": evidence["relevantTransactionId"],
        "evidence_verdict": evidence["evidenceVerdict"],
        "case_type": classification["case_type"],
        "severity": classification["severity"],
        "department": classification["department"],
        "agent_summary": drafted["agent_summary"],
        "recommended_next_action": safe_action["text"],
        "customer_reply": safe_reply["text"],
        "human_review_required": classification["human_review_required"],
        "confidence": _confidence_for(evidence, case_type),
        "reason_codes": reason_codes,
    }
