'use strict';

// Lightweight semantic validation independent of JSON Schema. Returns
// { ok: true } or { ok: false, status, message }. Never throws.
function validateRequest(body) {
  if (body === null || typeof body !== 'object' || Array.isArray(body)) {
    return { ok: false, status: 400, message: 'Request body must be a JSON object.' };
  }
  if (!('ticket_id' in body) || typeof body.ticket_id !== 'string' || body.ticket_id.trim() === '') {
    return { ok: false, status: 400, message: 'Field "ticket_id" is required and must be a non-empty string.' };
  }
  if (!('complaint' in body) || typeof body.complaint !== 'string') {
    return { ok: false, status: 400, message: 'Field "complaint" is required and must be a string.' };
  }
  if (body.complaint.trim() === '') {
    return { ok: false, status: 422, message: 'Field "complaint" must not be empty.' };
  }
  if ('transaction_history' in body && body.transaction_history != null && !Array.isArray(body.transaction_history)) {
    return { ok: false, status: 400, message: 'Field "transaction_history" must be an array.' };
  }
  return { ok: true };
}

module.exports = { validateRequest };
