import json
import os

import jsonschema

from app.pipeline import analyze

HERE = os.path.dirname(__file__)
SCHEMA = os.path.join(HERE, "..", "..", "spec", "response.schema.json")
SAMPLES = os.path.join(HERE, "..", "..", "samples", "sample_cases.json")

with open(SCHEMA, "r", encoding="utf-8") as fh:
    RESPONSE_SCHEMA = json.load(fh)
with open(SAMPLES, "r", encoding="utf-8") as fh:
    _data = json.load(fh)
CASES = _data if isinstance(_data, list) else _data["cases"]


def test_responses_match_schema():
    validator = jsonschema.Draft7Validator(RESPONSE_SCHEMA)
    for sample in CASES:
        out = analyze(sample["input"])
        errors = sorted(validator.iter_errors(out), key=lambda e: e.path)
        assert not errors, "%s: %s" % (sample["expected_output"]["ticket_id"], [e.message for e in errors])


def test_no_extra_fields():
    allowed = set(RESPONSE_SCHEMA["properties"].keys())
    out = analyze(CASES[0]["input"])
    assert set(out.keys()).issubset(allowed)
