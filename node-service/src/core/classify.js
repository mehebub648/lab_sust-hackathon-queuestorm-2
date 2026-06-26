'use strict';

// case_type detection. First match wins, in priority order. Operates on the
// lower-cased, digit-normalized complaint (signals.lower).
// Order matters: more specific / higher-risk patterns are checked first.
const CASE_PATTERNS = [
  ['phishing_or_social_engineering', /\b(otp|o\.t\.p|one[- ]?time[- ]?password|pin\b|cvv|verification code|security code|password)\b|ওটিপি|পিন|পাসওয়ার্ড|(asked|asking|ask).{0,20}(code|otp|pin|password)|claiming to be|pretend(ing)? to be|suspicious (call|sms|message|link)/i],
  ['duplicate_payment', /\b(twice|two times|double( charge| paid| deduct)|duplicate|charged twice|deducted twice|paid twice)\b|দুইবার|দুবার/i],
  ['agent_cash_in_issue', /\bcash[- ]?in\b|cash in|agent.{0,20}(deposit|cash)|ক্যাশ[- ]?ইন|ক্যাশইন/i],
  ['merchant_settlement_delay', /\bsettlement\b|\bsettle\b|payout|not settled|সেটেলমেন্ট/i],
  ['payment_failed', /\b(failed|fail|unsuccessful|declined)\b|did ?n['o]t (go through|complete)|ফেল|ব্যর্থ/i],
  ['wrong_transfer', /wrong (number|transfer|recipient|person|account|payee)|sent.{0,30}wrong|transfer.{0,20}wrong|ভুল (নম্বর|নাম্বার|নম্বরে|ট্রান্সফার|মানুষ)|wrong person|\b(sent|send|transfer(?:red)?|pathai|pathaisi|পাঠ)\b[^.?!]{0,80}\b(did ?n['o]?t|didn['o]?t|do ?n['o]?t|has ?n['o]?t|have ?n['o]?t|never|not)\b[^.?!]{0,25}\b(get|got|getting|receive[d]?|reach(?:ed)?|arrive[d]?)\b|\b(sent|send|transfer(?:red)?|pathai|pathaisi|পাঠ)\b[^.?!]{0,80}(pai ?nai|paini|পায়নি|পাইনি|পাইনাই)/i],
  ['refund_request', /\brefund|money back|changed my mind|change of mind|cancel( my| the)?|ফেরত|রিফান্ড/i],
];

function detectCaseType(signals) {
  const text = signals.lower;
  for (const [type, re] of CASE_PATTERNS) {
    if (re.test(text)) return type;
  }
  return 'other';
}

function isChangeOfMind(signals) {
  return /changed my mind|change of mind|don['o]t want|no longer (want|need)|by mistake i ordered/i.test(signals.lower);
}

const MAX_BY_INDEX = ['low', 'medium', 'high', 'critical'];
function bump(sev) {
  const i = MAX_BY_INDEX.indexOf(sev);
  return MAX_BY_INDEX[Math.min(i + 1, MAX_BY_INDEX.length - 1)];
}

function bigAmount(signals) {
  return signals.amounts.some((a) => a >= 100000);
}

// Produce severity, department, human_review_required from case_type + evidence.
function classify(caseType, evidence, signals) {
  const matched = evidence.relevantTransactionId != null;
  const inconsistent = evidence.evidenceVerdict === 'inconsistent';
  const changeOfMind = caseType === 'refund_request' && isChangeOfMind(signals);

  let severity;
  let department;
  let human;

  switch (caseType) {
    case 'phishing_or_social_engineering':
      severity = 'critical';
      department = 'fraud_risk';
      human = true;
      break;
    case 'wrong_transfer':
      severity = matched ? (inconsistent ? 'medium' : 'high') : 'medium';
      department = 'dispute_resolution';
      human = matched; // consistent/inconsistent -> true; ambiguous (null) -> false
      break;
    case 'payment_failed':
      severity = 'high';
      department = 'payments_ops';
      human = false;
      break;
    case 'duplicate_payment':
      severity = 'high';
      department = 'payments_ops';
      human = true;
      break;
    case 'agent_cash_in_issue':
      severity = 'high';
      department = 'agent_operations';
      human = true;
      break;
    case 'merchant_settlement_delay':
      severity = 'medium';
      department = 'merchant_operations';
      human = false;
      break;
    case 'refund_request':
      if (changeOfMind) {
        severity = 'low';
        department = 'customer_support';
        human = false;
      } else {
        severity = 'medium';
        department = 'dispute_resolution';
        human = true;
      }
      break;
    default: // other
      severity = 'low';
      department = 'customer_support';
      human = false;
  }

  // Amount-based escalation.
  if (bigAmount(signals) && caseType !== 'phishing_or_social_engineering') {
    severity = bump(severity);
    human = true;
  }
  if (inconsistent) human = true;

  return { case_type: caseType, severity, department, human_review_required: human, change_of_mind: changeOfMind };
}

module.exports = { detectCaseType, classify, isChangeOfMind };
