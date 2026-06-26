"""Optional LLM enhancement, fully behind LLM_ENABLED (mirrors node-service/core/llm.js).
The service scores fully on the deterministic rules path. The LLM only polishes wording;
it never sets enums, the verdict, or the relevant transaction id. After any LLM call the
caller MUST re-run the safety filter (the pipeline does this)."""
import json
import os
import urllib.request


def llm_enabled():
    return str(os.environ.get("LLM_ENABLED", "false")).lower() == "true"


def polish(draft, lang, case_type):
    if not llm_enabled():
        return None
    api_key = os.environ.get("OPENAI_API_KEY")
    provider = (os.environ.get("LLM_PROVIDER") or "openai").lower()
    if not api_key or provider != "openai":
        return None

    model = os.environ.get("MODEL_NAME", "gpt-4o-mini")
    timeout_s = float(os.environ.get("LLM_TIMEOUT_MS", "8000")) / 1000.0

    system = (
        "You polish a customer-support reply for a digital finance platform. "
        "You MUST NOT change the meaning, the case classification, or any routing. "
        "You MUST NOT ask for PIN, OTP, password, CVV, or card numbers. "
        "You MUST NOT promise refunds, reversals, unblocks, or recovery. "
        "Only refer customers to official channels. Keep it concise and professional. "
        "Return ONLY the improved reply text, no preamble."
    )
    user = "Language: %s\nCase type: %s\nDraft reply: %s" % (lang, case_type, draft)

    payload = json.dumps({
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json", "Authorization": "Bearer %s" % api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data.get("choices", [{}])[0].get("message", {}).get("content")
        return text.strip() if text and text.strip() else None
    except Exception:
        return None
