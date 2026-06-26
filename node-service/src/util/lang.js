'use strict';

// Bangla digit -> ASCII digit
const BN_DIGITS = { '০': '0', '১': '1', '২': '2', '৩': '3', '৪': '4', '৫': '5', '৬': '6', '৭': '7', '৮': '8', '৯': '9' };

function normalizeDigits(text) {
  if (!text) return '';
  return String(text).replace(/[০-৯]/g, (d) => BN_DIGITS[d] || d);
}

// Bangla unicode block U+0980–U+09FF
const BANGLA_RE = /[ঀ-৿]/;
const LATIN_RE = /[A-Za-z]/;

// Decide reply language. Honour an explicit request.language when valid,
// otherwise detect from the complaint text.
function detectLanguage(complaint, declared) {
  if (declared === 'en' || declared === 'bn' || declared === 'mixed') return declared;
  const hasBangla = BANGLA_RE.test(complaint || '');
  const hasLatin = LATIN_RE.test(complaint || '');
  if (hasBangla && hasLatin) return 'mixed';
  if (hasBangla) return 'bn';
  return 'en';
}

module.exports = { normalizeDigits, detectLanguage };
