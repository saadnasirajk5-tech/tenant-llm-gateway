import re    
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator  

SourceChannel = Literal["web", "email", "chat", "api"]     

TicketCategory = Literal[
    "refund_request",
    "billing",
    "technical",
    "account",
    "general",
]
TicketUrgency = Literal["low", "medium", "high", "critical"]
class TriageRequest(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid", 
        str_strip_whitespace=True, 
        hide_input_in_errors=True,  
    )
    ticket_text: str = Field(min_length=10, max_length=15_000) 
    ticket_id :str | None = Field(default=None, min_length=1, max_length=64)
    source_channel: SourceChannel = "api"  
    order_id: str | None = Field(default=None) 
    
    
    @field_validator("order_id") 
    @classmethod 
    def validate_order_id(cls,value:str |None) -> str|None:
        if value is None:
            return None 
        cleaned = value.strip().upper() 
        if not re.fullmatch(r"ORD-\d{4,12}", cleaned): 
            raise ValueError("order_id must match ORD-<4 to 12 digits>")
        return cleaned 
    
    
    
    
    
    
class ExtractedTicketAnalysis(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        str_strip_whitespace=True,
        hide_input_in_errors=True,
    )
    category: TicketCategory
    urgency: TicketUrgency
    summary: str = Field(min_length=5, max_length=500)
    suggested_reply: str = Field(min_length=5, max_length=2000)
    confidence: float = Field(ge=0.0, le=1.0)
    requires_human_approval: bool = False
    

    
    @field_validator("category", "urgency", mode="before") 
    @classmethod 
    def normalize_labels(cls, value:object) -> object:
        if isinstance(value,str): 
            return value.strip().lower() 
        return value    
    
    @model_validator(mode="after") 
    def enforce_human_approval(self) -> "ExtractedTicketAnalysis":
        if self.category == "refund_request" or self.urgency == "critical":
            self.requires_human_approval = True 
        return self  
    
    
    
    
    
    
class TriageResponse(BaseModel): 
    model_config = ConfigDict(strict=True, extra="forbid") 
    ticket_id: str| None = None 
    analysis : ExtractedTicketAnalysis 
    model :str 
    used_fallback :bool 
    prompt_tokens: int=Field(ge=0) 
    completion_tokens:int = Field(ge=0) 
    cost_usd: Decimal = Field(ge=Decimal("0")) 


















