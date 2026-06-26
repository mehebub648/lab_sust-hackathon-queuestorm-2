'use strict';

// OPTIONAL LLM enhancement, fully behind LLM_ENABLED. The service scores fully on
// the deterministic rules path; the LLM only *polishes* wording. It never sets enums,
// the verdict, or the relevant transaction id. After any LLM call the caller MUST
// re-run the safety filter (the pipeline does this).

const { log } = require('../util/logger');

function llmEnabled() {
  return String(process.env.LLM_ENABLED).toLowerCase() === 'true';
}

// Returns null when disabled / unconfigured / on any error or timeout — caller falls
// back to the rules text. We deliberately keep this dependency-free (global fetch,
// Node 18+) so no provider SDK is required at build time.
async function polish(draft, context) {
  if (!llmEnabled()) return null;
  const apiKey = process.env.OPENAI_API_KEY;
  const provider = (process.env.LLM_PROVIDER || 'openai').toLowerCase();
  if (!apiKey) return null;
  if (provider !== 'openai') {
    // Only the OpenAI-compatible chat path is wired here; extend as needed.
    log('llm_unsupported_provider', { provider });
    return null;
  }

  const model = process.env.MODEL_NAME || 'gpt-4o-mini';
  const timeoutMs = Number(process.env.LLM_TIMEOUT_MS || 8000);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const system = [
    'You polish a customer-support reply for a digital finance platform.',
    'You MUST NOT change the meaning, the case classification, or any routing.',
    'You MUST NOT ask for PIN, OTP, password, CVV, or card numbers.',
    'You MUST NOT promise refunds, reversals, unblocks, or recovery.',
    'Only refer customers to official channels. Keep it concise and professional.',
    'Return ONLY the improved reply text, no preamble.',
  ].join(' ');

  const user = [
    `Language: ${context.lang}`,
    `Case type: ${context.caseType}`,
    `Draft reply: ${draft}`,
  ].join('\n');

  try {
    const res = await fetch('https://api.openai.com/v1/chat/completions', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${apiKey}`,
      },
      body: JSON.stringify({
        model,
        // gpt-5 family (reasoning models) only accept the default temperature;
        // sending a custom value 400s. Older chat models keep the low value.
        ...(/^gpt-5/.test(model) ? {} : { temperature: 0.2 }),
        messages: [
          { role: 'system', content: system },
          { role: 'user', content: user },
        ],
      }),
      signal: controller.signal,
    });
    if (!res.ok) {
      log('llm_http_error', { status: res.status });
      return null;
    }
    const data = await res.json();
    const text = data && data.choices && data.choices[0] && data.choices[0].message
      ? data.choices[0].message.content
      : null;
    return text && text.trim() ? text.trim() : null;
  } catch (e) {
    log('llm_error', { name: e && e.name });
    return null;
  } finally {
    clearTimeout(timer);
  }
}

module.exports = { llmEnabled, polish };
