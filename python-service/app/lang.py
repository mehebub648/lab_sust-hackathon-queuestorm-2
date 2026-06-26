"""Language detection and Bangla-digit normalization (mirrors node-service/util/lang.js)."""
import re

_BN_DIGITS = {"০": "0", "১": "1", "২": "2", "৩": "3", "৪": "4", "৫": "5", "৬": "6", "৭": "7", "৮": "8", "৯": "9"}
_BANGLA_RE = re.compile(r"[ঀ-৿]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def normalize_digits(text):
    if not text:
        return ""
    return "".join(_BN_DIGITS.get(ch, ch) for ch in str(text))


def detect_language(complaint, declared=None):
    if declared in ("en", "bn", "mixed"):
        return declared
    text = complaint or ""
    has_bn = bool(_BANGLA_RE.search(text))
    has_latin = bool(_LATIN_RE.search(text))
    if has_bn and has_latin:
        return "mixed"
    if has_bn:
        return "bn"
    return "en"
