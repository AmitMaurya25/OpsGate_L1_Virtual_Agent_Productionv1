from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


RouteName = Literal[
    "guardrail_block",
    "model_error",
    "normal_chat",
    "hybrid_rag",
    "mcp_tool_lookup",
    "ticket_escalation_hitl",
]


class GuardrailResult(BaseModel):
    allowed: bool
    reason: str = ""
    matched_rule: str = "PASS"


class KBDocument(BaseModel):
    id: str
    title: str
    category: str
    section: str
    content: str
    chunks: int = 1
    updated_at: str = ""


class TicketDraft(BaseModel):
    ticket_id: str
    subject: str
    category: str
    priority: Literal["P1", "P2", "P3", "P4"] = "P3"
    routed_team: str
    team_email: str
    assigned_person: str
    actions_taken: List[str] = Field(default_factory=list)
    approved: bool = False


class AgentResponse(BaseModel):
    role: Literal["assistant"] = "assistant"
    route: RouteName
    badge: str
    content: str
    latency_ms: int = 0
    rag_confidence: float = 0.0
    citations: List[str] = Field(default_factory=list)
    tool_outputs: Dict[str, Any] = Field(default_factory=dict)
    hitl: Optional[TicketDraft] = None


class UserPromptInput(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)

    @field_validator("text")
    @classmethod
    def strip_and_validate(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Prompt cannot be empty or whitespace only.")
        return cleaned
