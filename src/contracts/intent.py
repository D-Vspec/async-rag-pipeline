from pydantic import BaseModel, Field
from typing import List
import uuid

class IntentContract(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    query: str
    domain: str
    intent_hints: List[str]
    trace_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    deadline_ms: int = 2200
    contract_version: str = "1.0"
