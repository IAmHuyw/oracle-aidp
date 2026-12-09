"""Strict Allowlist DTOs for LLM Egress (Zero-PII outbound boundary).

Only business/financial attributes required for banking reasoning are included here.
Sensitive PII columns (`phone`, `email`, `national_id`, `address`, `card_number`,
`date_of_birth`, `password_hash`) are structurally excluded by Pydantic `extra='ignore'`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class LlmCustomerDTO(BaseModel):
    """Strict allowlist customer profile safe to send to external LLMs."""

    model_config = ConfigDict(extra="ignore")

    cif: str
    full_name: str = ""  # Tokenized by LlmPrivacyGateway if strict name masking enabled
    segment: str = ""
    branch_id: str = ""
    branch_name: str = ""
    rm_name: str = ""
    total_assets: float = 0.0
    casa_balance: float = 0.0
    total_deposit_balance: float = 0.0
    loan_remaining_balance: float = 0.0
    credit_rating: str = ""
    propensity_score: float = 0.0
    sales_suppressed: int = 0
    open_incident_count: int = 0
    open_ticket_id: Optional[str] = None
    cooling_off_passed: Optional[int] = None
    next_best_offer_code: str = ""
    next_best_offer: str = ""
    next_best_action: str = ""
    rm_action_guidance: str = ""
    core_crm_status: str = ""
    balance_diff: float = 0.0
    maturing_within_15d: int = 0
    days_to_maturity: Optional[int] = None


class LlmDepositDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    account_id: str = ""
    balance: float = 0.0
    interest_rate: float = 0.0
    maturity_date: str = ""
    days_to_maturity: Optional[int] = None
    status: str = ""


class LlmCardDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    card_id: str = ""
    card_type: str = ""
    credit_limit: float = 0.0
    current_balance: float = 0.0
    status: str = ""


class LlmLoanDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    loan_id: str = ""
    loan_type: str = ""
    remaining_balance: float = 0.0
    interest_rate: float = 0.0
    status: str = ""


class LlmInteractionDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    interaction_date: str = ""
    channel: str = ""
    interaction_type: str = ""
    notes: str = ""  # Scrubbed by LlmPrivacyGateway free-text tokenizer


def to_llm_customer_dict(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Project any raw DB customer dict through the strict LlmCustomerDTO allowlist."""
    if not isinstance(raw, dict):
        return {}
    normalized = {**raw, "cif": str(raw.get("cif", ""))}
    return LlmCustomerDTO.model_validate(normalized).model_dump(exclude_none=True)
