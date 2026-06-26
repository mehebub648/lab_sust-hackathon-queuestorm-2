"""Pydantic models for OpenAPI documentation. NOTE: request validation and HTTP status
codes are handled manually in main.py (see validate.py) so we can return 400 vs 422
exactly as the contract requires; these models are primarily for docs/typing."""
from typing import List, Optional, Any, Dict
from pydantic import BaseModel


class TransactionItem(BaseModel):
    transaction_id: str
    timestamp: Optional[str] = None
    type: str
    amount: float
    counterparty: Optional[str] = None
    status: str


class AnalyzeRequest(BaseModel):
    ticket_id: str
    complaint: str
    language: Optional[str] = None
    channel: Optional[str] = None
    user_type: Optional[str] = None
    campaign_context: Optional[str] = None
    transaction_history: Optional[List[TransactionItem]] = None
    metadata: Optional[Dict[str, Any]] = None


class AnalyzeResponse(BaseModel):
    ticket_id: str
    relevant_transaction_id: Optional[str]
    evidence_verdict: str
    case_type: str
    severity: str
    department: str
    agent_summary: str
    recommended_next_action: str
    customer_reply: str
    human_review_required: bool
    confidence: Optional[float] = None
    reason_codes: Optional[List[str]] = None
