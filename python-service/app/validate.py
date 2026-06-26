"""Lightweight semantic validation independent of Pydantic, so we control HTTP codes
exactly (mirrors node-service/core/validate.js). Returns (ok, status, message)."""


def validate_request(body):
    if not isinstance(body, dict):
        return False, 400, "Request body must be a JSON object."
    tid = body.get("ticket_id")
    if not isinstance(tid, str) or tid.strip() == "":
        return False, 400, 'Field "ticket_id" is required and must be a non-empty string.'
    complaint = body.get("complaint")
    if not isinstance(complaint, str):
        return False, 400, 'Field "complaint" is required and must be a string.'
    if complaint.strip() == "":
        return False, 422, 'Field "complaint" must not be empty.'
    hist = body.get("transaction_history")
    if "transaction_history" in body and hist is not None and not isinstance(hist, list):
        return False, 400, 'Field "transaction_history" must be an array.'
    return True, 200, None
