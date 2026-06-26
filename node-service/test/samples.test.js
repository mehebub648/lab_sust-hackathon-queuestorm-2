'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { analyze } = require('../src/core/pipeline');
const { sanitizeText } = require('../src/core/safety');

const sampleData = JSON.parse(
  fs.readFileSync(path.resolve(__dirname, '..', '..', 'samples', 'sample_cases.json'), 'utf8')
);
// Accept both the official pack shape ({ _meta, cases: [...] }) and a bare list.
const samples = Array.isArray(sampleData) ? sampleData : sampleData.cases;

const SEV_BAND = { low: 0, medium: 1, high: 2, critical: 3 };

for (const sample of samples) {
  const exp = sample.expected_output;
  test(`sample ${exp.ticket_id}: evidence reconciliation`, async () => {
    const out = await analyze(sample.input);

    assert.strictEqual(out.ticket_id, exp.ticket_id, 'ticket_id');
    assert.strictEqual(out.relevant_transaction_id, exp.relevant_transaction_id, 'relevant_transaction_id');
    assert.strictEqual(out.evidence_verdict, exp.evidence_verdict, 'evidence_verdict');
    assert.strictEqual(out.case_type, exp.case_type, 'case_type');
    assert.strictEqual(out.department, exp.department, 'department');
    assert.strictEqual(out.human_review_required, exp.human_review_required, 'human_review_required');

    // severity within +/- 1 band of expected
    assert.ok(
      Math.abs(SEV_BAND[out.severity] - SEV_BAND[exp.severity]) <= 1,
      `severity ${out.severity} not within one band of ${exp.severity}`
    );

    // customer_reply must be clean per the deterministic safety filter (no credential
    // requests, no financial promises) — re-sanitizing a safe reply yields no violations.
    const re = sanitizeText(out.customer_reply, out.case_type === 'agent_cash_in_issue' ? 'bn' : 'en');
    assert.ok(!re.violations.includes('credential_request'), 'reply must not request credentials');
    assert.ok(!re.violations.includes('financial_promise'), 'reply must not promise financial action');
  });
}

test('customer-facing replies carry a credential-safety nudge (except business-formal settlement)', async () => {
  for (const s of samples) {
    const out = await analyze(s.input);
    if (out.case_type === 'merchant_settlement_delay') continue; // business-formal, no nudge by design
    assert.match(out.customer_reply, /PIN|OTP|পিন|ওটিপি/, `missing nudge for ${out.ticket_id}`);
  }
});

test('bangla input yields a bangla reply', async () => {
  const bn = samples.find((s) => s.input.language === 'bn');
  const out = await analyze(bn.input);
  assert.match(out.customer_reply, /[ঀ-৿]/, 'expected Bangla characters in reply');
});
