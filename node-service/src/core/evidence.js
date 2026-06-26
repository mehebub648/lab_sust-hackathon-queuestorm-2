'use strict';

const { normalizeDigits } = require('../util/lang');

// --- Signal extraction ----------------------------------------------------

const TIME_HINTS = [
  'this morning', 'this afternoon', 'this evening', 'tonight', 'yesterday', 'today',
  'last night', 'just now', 'আজ', 'গতকাল', 'সকালে', 'দুপুরে', 'বিকেলে', 'রাতে',
];

function extractSignals(complaint) {
  const raw = complaint || '';
  // Normalize Bangla digits and fold curly apostrophes to a straight ' so that
  // contraction patterns ("didn't", "don't") match regardless of quote style.
  const norm = normalizeDigits(raw).replace(/[‘’‛]/g, "'");
  const lower = norm.toLowerCase();

  // Quoted transaction id, e.g. "TXN-9101" or "TXN 9101".
  let txnId = null;
  const idMatch = norm.match(/\bTXN[-\s]?(\d+)\b/i);
  if (idMatch) txnId = 'TXN-' + idMatch[1];

  // Amounts: 2-7 digit standalone numbers, commas stripped, excluding phone/id digits.
  const amounts = [];
  // First remove TXN ids and long digit runs (phone numbers) so we don't pick their digits.
  const cleaned = norm
    .replace(/\bTXN[-\s]?\d+\b/gi, ' ')
    .replace(/[+]?\d[\d\s-]{8,}\d/g, ' '); // phone-like runs (>=10 digits)
  // 2-7 digit integers or comma-grouped numbers, each with an optional 1-2 digit
  // decimal part (e.g. "99.50", "1,200.5"). Bare "tk"/"taka"/"BDT" suffixes are
  // ignored by the word boundary; the number itself is what we capture.
  const numRe = /\b(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{2,7}(?:\.\d{1,2})?)\b/g;
  let m;
  while ((m = numRe.exec(cleaned)) !== null) {
    const n = Number(m[1].replace(/,/g, ''));
    if (Number.isFinite(n) && n >= 10) amounts.push(n);
  }

  const timeHints = TIME_HINTS.filter((h) => lower.includes(h));

  return { txnId, amounts, timeHints, lower, norm };
}

// --- Transaction matching -------------------------------------------------

function tsMillis(t) {
  const v = Date.parse(t || '');
  return Number.isFinite(v) ? v : null;
}

// Transaction types implied by a case_type, used to narrow candidates.
const TYPE_FOR_CASE = {
  wrong_transfer: ['transfer'],
  payment_failed: ['payment'],
  refund_request: ['payment', 'refund'],
  duplicate_payment: ['payment'],
  merchant_settlement_delay: ['settlement'],
  agent_cash_in_issue: ['cash_in'],
};

function findDuplicateGroup(history, signals) {
  // Group by amount + counterparty + type, find a group of >=2 within ~120s.
  const byKey = {};
  for (const t of history) {
    const key = `${t.amount}|${t.counterparty || ''}|${t.type}`;
    (byKey[key] = byKey[key] || []).push(t);
  }
  let best = null;
  for (const key of Object.keys(byKey)) {
    const group = byKey[key];
    if (group.length < 2) continue;
    const sorted = group
      .slice()
      .sort((a, b) => (tsMillis(a.timestamp) || 0) - (tsMillis(b.timestamp) || 0));
    // require at least one near-pair within 120s when timestamps are present
    let close = true;
    for (let i = 1; i < sorted.length; i += 1) {
      const a = tsMillis(sorted[i - 1].timestamp);
      const b = tsMillis(sorted[i].timestamp);
      if (a != null && b != null && Math.abs(b - a) > 120000) close = false;
    }
    if (!close) continue;
    const amt = sorted[0].amount;
    const preferred = signals.amounts.length === 0 || signals.amounts.includes(amt);
    if (!best || (preferred && !best.preferred)) {
      best = { group: sorted, preferred };
    }
  }
  return best ? best.group : null;
}

// Returns { relevantTransactionId, evidenceVerdict, established }.
function matchTransaction(history, signals, caseType) {
  const hist = Array.isArray(history) ? history.filter((t) => t && typeof t === 'object') : [];
  if (hist.length === 0) {
    return { relevantTransactionId: null, evidenceVerdict: 'insufficient_data', established: false };
  }

  // 1. Quoted transaction id wins outright.
  if (signals.txnId) {
    const hit = hist.find((t) => String(t.transaction_id).toUpperCase() === signals.txnId.toUpperCase());
    if (hit) {
      return verdictFor(hit, hist, caseType);
    }
  }

  // 2. Duplicate path: point at the second (later) identical charge.
  if (caseType === 'duplicate_payment') {
    const group = findDuplicateGroup(hist, signals);
    if (group && group.length >= 2) {
      // Point at the SECOND identical charge (the suspected duplicate), not the
      // last — for three or more identical charges the second is the first duplicate.
      const second = group[1];
      return { relevantTransactionId: second.transaction_id, evidenceVerdict: 'consistent', established: false };
    }
  }

  // 3/5. Need at least one concrete signal (amount) to match; otherwise do not guess.
  if (signals.amounts.length === 0) {
    return { relevantTransactionId: null, evidenceVerdict: 'insufficient_data', established: false };
  }

  // Filter by amount.
  let candidates = hist.filter((t) => signals.amounts.includes(Number(t.amount)));

  // Narrow by the type implied by the case, if that keeps at least one candidate.
  const wantTypes = TYPE_FOR_CASE[caseType];
  if (wantTypes) {
    const narrowed = candidates.filter((t) => wantTypes.includes(t.type));
    if (narrowed.length > 0) candidates = narrowed;
  }

  if (candidates.length === 0) {
    return { relevantTransactionId: null, evidenceVerdict: 'insufficient_data', established: false };
  }
  if (candidates.length === 1) {
    return verdictFor(candidates[0], hist, caseType);
  }

  // >1 candidates: same counterparty => established recipient; else ambiguous.
  const counterparties = new Set(candidates.map((t) => t.counterparty || ''));
  if (counterparties.size === 1 && (candidates[0].counterparty || '') !== '') {
    const latest = candidates
      .slice()
      .sort((a, b) => (tsMillis(b.timestamp) || 0) - (tsMillis(a.timestamp) || 0))[0];
    return verdictFor(latest, hist, caseType);
  }
  return { relevantTransactionId: null, evidenceVerdict: 'insufficient_data', established: false };
}

// Decide consistent vs inconsistent for a single matched transaction.
function verdictFor(txn, history, caseType) {
  let established = false;
  if (caseType === 'wrong_transfer') {
    const cp = txn.counterparty || '';
    const priorTransfers = history.filter(
      (t) => t.type === 'transfer' && (t.counterparty || '') === cp && cp !== ''
    );
    if (priorTransfers.length >= 2) established = true;
  }
  return {
    relevantTransactionId: txn.transaction_id,
    evidenceVerdict: established ? 'inconsistent' : 'consistent',
    established,
  };
}

module.exports = { extractSignals, matchTransaction };
