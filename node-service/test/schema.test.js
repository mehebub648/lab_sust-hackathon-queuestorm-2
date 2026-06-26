'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const Ajv = require('ajv');
const { analyze } = require('../src/core/pipeline');

const schema = JSON.parse(
  fs.readFileSync(path.resolve(__dirname, '..', '..', 'spec', 'response.schema.json'), 'utf8')
);
const sampleData = JSON.parse(
  fs.readFileSync(path.resolve(__dirname, '..', '..', 'samples', 'sample_cases.json'), 'utf8')
);
const samples = Array.isArray(sampleData) ? sampleData : sampleData.cases;

const ajv = new Ajv({ allErrors: true, strict: false });
const validate = ajv.compile(schema);

for (const sample of samples) {
  test(`schema valid: ${sample.expected_output.ticket_id}`, async () => {
    const out = await analyze(sample.input);
    const ok = validate(out);
    assert.ok(ok, `schema errors: ${JSON.stringify(validate.errors)}`);
  });
}

test('no extra/unknown fields beyond schema (additionalProperties:false enforced)', async () => {
  const out = await analyze(samples[0].input);
  const allowed = new Set(Object.keys(schema.properties));
  for (const k of Object.keys(out)) {
    assert.ok(allowed.has(k), `unexpected field in response: ${k}`);
  }
});
