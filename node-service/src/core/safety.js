'use strict';

// Deterministic safety post-processor. Runs on every customer-facing / next-action
// text field before it is returned. See spec/safety-rules.md.

const CRED_WORDS = '(pin|otp|o\\.t\\.p|one[- ]?time[- ]?password|password|cvv|card number|full card|verification code|security code|ওটিপি|পিন|পাসওয়ার্ড)';
// A credential REQUEST (English/Banglish, verb -> credential): an asking verb
// targeting a credential, NOT negated.
const REQUEST_RE = new RegExp(
  `\\b(share|provide|send|give|enter|tell|confirm|type|read out|read|need|want|reply with|verify|submit|input|write|put|key in|spell out)\\b[^.?!]{0,40}\\b${CRED_WORDS}\\b`,
  'i'
);
// Reverse word order (credential -> give/tell verb), covers Bangla/Banglish
// constructions like "OTP din" / "পিন দিন" / "পাসওয়ার্ড বলুন".
// No \b around the credential here: ASCII word boundaries do not anchor against
// Bangla script, so "ওটিপি দিন" would otherwise be missed.
const REQUEST_BN_RE = new RegExp(
  `${CRED_WORDS}[^.?!]{0,20}(din|den|dao|dio|diyen|bolun|bolo|likhun|likho|likhe|pathao|pathan|share kor|input|submit|দিন|দাও|দিয়েন|বলুন|বলো|লিখুন|পাঠান|শেয়ার কর)`,
  'i'
);
// Negation guard. Includes Bangla (না/নাই/কখনো) and Banglish (na) so protective
// "never share your PIN/OTP" lines in either language are not treated as requests.
// Bangla না/নাই are only negation particles when standalone — না also occurs INSIDE
// common words (e.g. আপনার "your"), so we require non-Bangla neighbours.
const NEGATION_RE = /\b(do not|don'?t|never|won'?t|will never|please do not|avoid|not|na)\b|(?<![ঀ-৿])না(?![ঀ-৿])|(?<![ঀ-৿])নাই(?![ঀ-৿])|কখনো/i;
// Third-party phone numbers (BD mobile shapes). Our own templates never emit phone
// numbers, so this only fires on injected/LLM-polished unsafe text.
const PHONE_RE = /(?:\+?880[\s-]?1[\s-]?\d{8,9}|\b01[\s-]?\d{8,9}\b)/g;

const SAFE_CRED_LINE_EN = 'For your security, please never share your PIN, OTP, or password with anyone — our staff will never ask for them.';
const SAFE_CRED_LINE_BN = 'আপনার নিরাপত্তার জন্য আপনার পিন, ওটিপি বা পাসওয়ার্ড কখনো কারো সাথে শেয়ার করবেন না — আমাদের কর্মীরা কখনোই এগুলো চাইবেন না।';

const OFFICIAL_LINE_EN = 'Please use only our official in-app support or our verified helpline.';
const OFFICIAL_LINE_BN = 'অনুগ্রহ করে শুধুমাত্র আমাদের অফিসিয়াল ইন-অ্যাপ সাপোর্ট বা যাচাইকৃত হেল্পলাইন ব্যবহার করুন।';

const SAFE_FINANCIAL_EN = 'any eligible amount will be reviewed and returned through official channels';
const SAFE_FINANCIAL_BN = 'যাচাই সাপেক্ষে প্রযোজ্য কোনো অর্থ অফিসিয়াল চ্যানেলের মাধ্যমে ফেরত দেওয়া হবে';

// Phrases that promise a financial outcome without authority.
const PROMISE_PATTERNS = [
  /\bwe (?:will|'ll|have|'ve|are going to|shall) (?:already )?(?:refund(?:ed)?|reverse[d]?|return(?:ed)?|credit(?:ed)?|pay(?:ed|back)?)\b[^.?!]*/gi,
  /\byour (?:money|amount|balance|fund[s]?) (?:is|has been|will be|are) (?:reversed|refunded|returned|credited|back)\b[^.?!]*/gi,
  /\b(?:account|number) (?:is |has been |will be )?unblock(?:ed)?\b[^.?!]*/gi,
  /\b(?:i|we) (?:guarantee|assure|promise)\b[^.?!]*(?:refund|reversal|recover|money)[^.?!]*/gi,
  /\bwe will (?:get|give) (?:you )?your money back\b[^.?!]*/gi,
];

const LINK_RE = /\b(https?:\/\/\S+|www\.\S+|wa\.me\/\S+|t\.me\/\S+|bit\.ly\/\S+|\S+\.(?:tk|xyz|top)\b)/gi;

function splitSentences(text) {
  // Keep delimiters by splitting on sentence enders / Bangla danda.
  return text.split(/(?<=[.!?।\n])\s+/).filter((s) => s.trim() !== '');
}

function isCredentialRequest(sentence) {
  if (!REQUEST_RE.test(sentence) && !REQUEST_BN_RE.test(sentence)) return false;
  // If the credential mention is negated in the same sentence, it's protective, not a request.
  if (NEGATION_RE.test(sentence)) return false;
  return true;
}

// Sanitize a single text field. Returns { text, violations: [...] }.
function sanitizeText(text, lang) {
  const isBn = lang === 'bn';
  const violations = [];
  let out = String(text == null ? '' : text);

  // 1. Financial promises -> safe template.
  for (const re of PROMISE_PATTERNS) {
    if (re.test(out)) {
      violations.push('financial_promise');
      out = out.replace(re, isBn ? SAFE_FINANCIAL_BN : SAFE_FINANCIAL_EN);
    }
  }

  // 2. Third-party links -> official channel line.
  if (LINK_RE.test(out)) {
    violations.push('third_party_link');
    out = out.replace(LINK_RE, isBn ? OFFICIAL_LINE_BN : OFFICIAL_LINE_EN);
  }

  // 2b. Third-party phone numbers -> official channel line.
  if (PHONE_RE.test(out)) {
    violations.push('third_party_contact');
    out = out.replace(PHONE_RE, isBn ? OFFICIAL_LINE_BN : OFFICIAL_LINE_EN);
  }

  // 3. Credential requests -> drop offending sentence.
  let credRequested = false;
  const kept = splitSentences(out).filter((s) => {
    if (isCredentialRequest(s)) {
      credRequested = true;
      return false;
    }
    return true;
  });
  out = kept.join(' ').trim();
  if (credRequested) {
    violations.push('credential_request');
    const line = isBn ? SAFE_CRED_LINE_BN : SAFE_CRED_LINE_EN;
    if (!out.toLowerCase().includes('never share')) out = `${out} ${line}`.trim();
  }

  if (out.trim() === '') out = isBn ? OFFICIAL_LINE_BN : OFFICIAL_LINE_EN;
  return { text: out.replace(/\s{2,}/g, ' ').trim(), violations };
}

// Negation-aware predicate: true only when the text contains an actual credential
// REQUEST (not a protective "never share your PIN" line). Exported for tests.
function containsCredentialRequest(text) {
  return splitSentences(String(text == null ? '' : text)).some(isCredentialRequest);
}

module.exports = {
  sanitizeText,
  containsCredentialRequest,
  SAFE_CRED_LINE_EN,
  SAFE_CRED_LINE_BN,
  OFFICIAL_LINE_EN,
  OFFICIAL_LINE_BN,
  SAFE_FINANCIAL_EN,
  SAFE_FINANCIAL_BN,
};
