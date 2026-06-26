'use strict';

// Regression tests for evidence/classification hardening that the public sample
// pack does not directly exercise. See IMPROVEMENT_PLAN_1.md P0/P1 items.

const test = require('node:test');
const assert = require('node:assert');
const { analyze } = require('../src/core/pipeline');
const { detectCaseType } = require('../src/core/classify');
const { extractSignals } = require('../src/core/evidence');

test('transfer "not received" wording classifies as wrong_transfer (no literal "wrong")', () => {
  const phrasings = [
    'I sent 1000 to my brother yesterday but he says he didn\'t get it. Please check.',
    'I sent 1000 to my brother yesterday but he says he didn’t get it.', // curly apostrophe
    'I transferred 500 to my friend but he did not receive it',
    'sent 2000 to my sister but it never reached her account',
  ];
  for (const c of phrasings) {
    assert.strictEqual(detectCaseType(extractSignals(c)), 'wrong_transfer', c);
  }
});

test('decimal amounts in the complaint match decimal history amounts', async () => {
  const out = await analyze({
    ticket_id: 'DEC-1',
    complaint: 'I paid 99.50 and it failed but money was deducted.',
    transaction_history: [
      { transaction_id: 'TXN-D1', timestamp: '2026-04-14T10:00:00Z', type: 'payment', amount: 99.5, counterparty: 'M', status: 'failed' },
    ],
  });
  assert.strictEqual(out.relevant_transaction_id, 'TXN-D1');
  assert.strictEqual(out.case_type, 'payment_failed');
});

test('three identical charges point at the SECOND (first duplicate), not the last', async () => {
  const out = await analyze({
    ticket_id: 'DUP-3',
    complaint: 'I was charged twice for 850.',
    transaction_history: [
      { transaction_id: 'TXN-A', timestamp: '2026-04-14T08:15:30Z', type: 'payment', amount: 850, counterparty: 'BILLER', status: 'completed' },
      { transaction_id: 'TXN-B', timestamp: '2026-04-14T08:15:40Z', type: 'payment', amount: 850, counterparty: 'BILLER', status: 'completed' },
      { transaction_id: 'TXN-C', timestamp: '2026-04-14T08:15:50Z', type: 'payment', amount: 850, counterparty: 'BILLER', status: 'completed' },
    ],
  });
  assert.strictEqual(out.case_type, 'duplicate_payment');
  assert.strictEqual(out.relevant_transaction_id, 'TXN-B');
});

test('two identical charges still point at the second (unchanged behavior)', async () => {
  const out = await analyze({
    ticket_id: 'DUP-2',
    complaint: 'I paid my bill once but was charged twice for 850.',
    transaction_history: [
      { transaction_id: 'TXN-1', timestamp: '2026-04-14T08:15:30Z', type: 'payment', amount: 850, counterparty: 'BILLER', status: 'completed' },
      { transaction_id: 'TXN-2', timestamp: '2026-04-14T08:15:42Z', type: 'payment', amount: 850, counterparty: 'BILLER', status: 'completed' },
    ],
  });
  assert.strictEqual(out.relevant_transaction_id, 'TXN-2');
});
