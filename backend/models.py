from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field, field_validator
from typing import Optional

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

class TransferStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    EXECUTED = "executed"
    REJECTED = "rejected"
    EXPIRED = "expired"

class TransferProposal(BaseModel):
    beneficiary: str = Field(min_length=2, max_length=100)
    account_reference: str = Field(min_length=4, max_length=34)
    amount: float = Field(gt=0, le=1_000_000)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    reference: Optional[str] = Field(default=None, max_length=140)

    @field_validator("beneficiary", "account_reference")
    @classmethod
    def no_control_chars(cls, value: str) -> str:
        if any(ord(c) < 32 for c in value):
            raise ValueError("Control characters are not allowed")
        return value.strip()

class DecisionRequest(BaseModel):
    decision: str = Field(pattern=r"^(approve|reject)$")
    confirmation_phrase: str = Field(min_length=10, max_length=200)
