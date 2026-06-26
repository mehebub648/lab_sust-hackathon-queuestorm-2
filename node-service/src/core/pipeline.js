'use strict';

const { detectLanguage } = require('../util/lang');
const { extractSignals, matchTransaction } = require('./evidence');
const { detectCaseType, classify } = require('./classify');
const reply = require('./reply');
const { sanitizeText } = require('./safety');
const llm = require('./llm');

// Confidence heuristic: how sure are we about the evidence reconciliation.
function confidenceFor(evidence, caseType) {
  if (caseType === 'phishing_or_social_engineering') return 0.9;
  if (evidence.evidenceVerdict === 'insufficient_data') return 0.4;
  if (evidence.evidenceVerdict === 'inconsistent') return 0.75;
  return 0.9;
}

// Full ticket -> response. Async only because of the optional LLM polish step.
async function analyze(body) {
  const complaint = body.complaint;
  const lang = detectLanguage(complaint, body.language);

  const signals = extractSignals(complaint);
  const caseType = detectCaseType(signals);
  const evidence = matchTransaction(body.transaction_history || [], signals, caseType);
  const classification = classify(caseType, evidence, signals);

  const drafted = reply.build({ caseType, evidence, classification, lang });

  // Optional LLM polish of the customer reply only, then ALWAYS re-run safety.
  let customerReplyText = drafted.customer_reply;
  if (llm.llmEnabled()) {
    const polished = await llm.polish(drafted.customer_reply, { lang, caseType });
    if (polished) customerReplyText = polished;
  }

  const safeReply = sanitizeText(customerReplyText, lang);
  const safeAction = sanitizeText(drafted.recommended_next_action, lang);

  const reasonCodes = [caseType, evidence.evidenceVerdict];
  if (evidence.established) reasonCodes.push('established_recipient');
  for (const v of safeReply.violations) reasonCodes.push(`safety:${v}`);

  return {
    ticket_id: body.ticket_id,
    relevant_transaction_id: evidence.relevantTransactionId,
    evidence_verdict: evidence.evidenceVerdict,
    case_type: classification.case_type,
    severity: classification.severity,
    department: classification.department,
    agent_summary: drafted.agent_summary,
    recommended_next_action: safeAction.text,
    customer_reply: safeReply.text,
    human_review_required: classification.human_review_required,
    confidence: confidenceFor(evidence, caseType),
    reason_codes: reasonCodes,
  };
}

module.exports = { analyze };
