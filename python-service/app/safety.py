"""Deterministic safety post-processor (mirrors node-service/core/safety.js)."""
import re

_CRED_WORDS = (r"(pin|otp|o\.t\.p|one[- ]?time[- ]?password|password|cvv|card number|full card"
               r"|verification code|security code|ওটিপি|পিন|পাসওয়ার্ড)")
# Credential REQUEST (English/Banglish, verb -> credential).
_REQUEST_RE = re.compile(
    r"\b(share|provide|send|give|enter|tell|confirm|type|read out|read|need|want|reply with"
    r"|verify|submit|input|write|put|key in|spell out)\b"
    r"[^.?!]{0,40}\b" + _CRED_WORDS + r"\b", re.I)
# Reverse order (credential -> give/tell verb): Bangla/Banglish "OTP din" / "পিন দিন".
# No \b around the credential: ASCII word boundaries do not anchor against Bangla
# script, so "ওটিপি দিন" would otherwise be missed.
_REQUEST_BN_RE = re.compile(
    _CRED_WORDS + r"[^.?!]{0,20}"
    r"(din|den|dao|dio|diyen|bolun|bolo|likhun|likho|likhe|pathao|pathan|share kor|input|submit"
    r"|দিন|দাও|দিয়েন|বলুন|বলো|লিখুন|পাঠান|শেয়ার কর)", re.I)
# Negation guard incl. Bangla (না/নাই/কখনো) and Banglish (na).
# Bangla না/নাই are only negation particles when standalone — না also occurs INSIDE
# common words (e.g. আপনার "your"), so we require non-Bangla neighbours.
_NEGATION_RE = re.compile(
    r"\b(do not|don'?t|never|won'?t|will never|please do not|avoid|not|na)\b"
    r"|(?<![ঀ-৿])না(?![ঀ-৿])|(?<![ঀ-৿])নাই(?![ঀ-৿])|কখনো", re.I)
# Third-party phone numbers (BD mobile shapes); our templates never emit these.
_PHONE_RE = re.compile(r"(?:\+?880[\s-]?1[\s-]?\d{8,9}|\b01[\s-]?\d{8,9}\b)")

SAFE_CRED_LINE_EN = ("For your security, please never share your PIN, OTP, or password with anyone — "
                     "our staff will never ask for them.")
SAFE_CRED_LINE_BN = ("আপনার নিরাপত্তার জন্য আপনার পিন, ওটিপি বা পাসওয়ার্ড কখনো কারো সাথে শেয়ার করবেন না — "
                     "আমাদের কর্মীরা কখনোই এগুলো চাইবেন না।")
OFFICIAL_LINE_EN = "Please use only our official in-app support or our verified helpline."
OFFICIAL_LINE_BN = "অনুগ্রহ করে শুধুমাত্র আমাদের অফিসিয়াল ইন-অ্যাপ সাপোর্ট বা যাচাইকৃত হেল্পলাইন ব্যবহার করুন।"
SAFE_FINANCIAL_EN = "any eligible amount will be reviewed and returned through official channels"
SAFE_FINANCIAL_BN = "যাচাই সাপেক্ষে প্রযোজ্য কোনো অর্থ অফিসিয়াল চ্যানেলের মাধ্যমে ফেরত দেওয়া হবে"

_PROMISE_PATTERNS = [
    re.compile(r"\bwe (?:will|'ll|have|'ve|are going to|shall) (?:already )?"
               r"(?:refund(?:ed)?|reverse[d]?|return(?:ed)?|credit(?:ed)?|pay(?:ed|back)?)\b[^.?!]*", re.I),
    re.compile(r"\byour (?:money|amount|balance|fund[s]?) (?:is|has been|will be|are) "
               r"(?:reversed|refunded|returned|credited|back)\b[^.?!]*", re.I),
    re.compile(r"\b(?:account|number) (?:is |has been |will be )?unblock(?:ed)?\b[^.?!]*", re.I),
    re.compile(r"\b(?:i|we) (?:guarantee|assure|promise)\b[^.?!]*(?:refund|reversal|recover|money)[^.?!]*", re.I),
    re.compile(r"\bwe will (?:get|give) (?:you )?your money back\b[^.?!]*", re.I),
]
_LINK_RE = re.compile(r"\b(https?://\S+|www\.\S+|wa\.me/\S+|t\.me/\S+|bit\.ly/\S+|\S+\.(?:tk|xyz|top)\b)", re.I)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?।\n])\s+")


def _split_sentences(text):
    return [s for s in _SENT_SPLIT_RE.split(text) if s.strip() != ""]


def _is_credential_request(sentence):
    if not _REQUEST_RE.search(sentence) and not _REQUEST_BN_RE.search(sentence):
        return False
    if _NEGATION_RE.search(sentence):
        return False
    return True


def contains_credential_request(text):
    return any(_is_credential_request(s) for s in _split_sentences(str(text or "")))


def sanitize_text(text, lang):
    is_bn = lang == "bn"
    violations = []
    out = "" if text is None else str(text)

    for rx in _PROMISE_PATTERNS:
        if rx.search(out):
            violations.append("financial_promise")
            out = rx.sub(SAFE_FINANCIAL_BN if is_bn else SAFE_FINANCIAL_EN, out)

    if _LINK_RE.search(out):
        violations.append("third_party_link")
        out = _LINK_RE.sub(OFFICIAL_LINE_BN if is_bn else OFFICIAL_LINE_EN, out)

    if _PHONE_RE.search(out):
        violations.append("third_party_contact")
        out = _PHONE_RE.sub(OFFICIAL_LINE_BN if is_bn else OFFICIAL_LINE_EN, out)

    cred_requested = False
    kept = []
    for s in _split_sentences(out):
        if _is_credential_request(s):
            cred_requested = True
            continue
        kept.append(s)
    out = " ".join(kept).strip()
    if cred_requested:
        violations.append("credential_request")
        line = SAFE_CRED_LINE_BN if is_bn else SAFE_CRED_LINE_EN
        if "never share" not in out.lower():
            out = (out + " " + line).strip()

    if out.strip() == "":
        out = OFFICIAL_LINE_BN if is_bn else OFFICIAL_LINE_EN

    out = re.sub(r"\s{2,}", " ", out).strip()
    return {"text": out, "violations": violations}
