'use strict';

// spec/ is authoritative. We load it at startup with a hard-coded fallback so the
// service never fails to boot if the file path differs in a packaged image.
const fs = require('fs');
const path = require('path');

const FALLBACK = {
  language: ['en', 'bn', 'mixed'],
  channel: ['in_app_chat', 'call_center', 'email', 'merchant_portal', 'field_agent'],
  user_type: ['customer', 'merchant', 'agent', 'unknown'],
  transaction_type: ['transfer', 'payment', 'cash_in', 'cash_out', 'settlement', 'refund'],
  transaction_status: ['completed', 'failed', 'pending', 'reversed'],
  evidence_verdict: ['consistent', 'inconsistent', 'insufficient_data'],
  case_type: [
    'wrong_transfer', 'payment_failed', 'refund_request', 'duplicate_payment',
    'merchant_settlement_delay', 'agent_cash_in_issue', 'phishing_or_social_engineering', 'other',
  ],
  severity: ['low', 'medium', 'high', 'critical'],
  department: [
    'customer_support', 'dispute_resolution', 'payments_ops',
    'merchant_operations', 'agent_operations', 'fraud_risk',
  ],
};

let enums = FALLBACK;
try {
  const specPath = path.resolve(__dirname, '..', '..', '..', 'spec', 'enums.json');
  if (fs.existsSync(specPath)) {
    enums = JSON.parse(fs.readFileSync(specPath, 'utf8'));
  }
} catch (_e) {
  enums = FALLBACK;
}

module.exports = enums;
