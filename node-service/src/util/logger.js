'use strict';

// Minimal, PII-safe logger. We deliberately never log request/response bodies,
// complaint text, transaction data, prompts, or secrets — only coarse events.
function log(event, fields) {
  const safe = Object.assign({ event, ts: new Date().toISOString() }, fields || {});
  // eslint-disable-next-line no-console
  console.log(JSON.stringify(safe));
}

module.exports = { log };
