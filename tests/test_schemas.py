from decimal import Decimal
import pytest
from pydantic import ValidationError

from app.config import settings
from app.schemas import ExtractedTicketAnalysis, TriageRequest, TriageResponse
        

# Test 1: Giant 50,000-character ticket gets blocked locally 
def test_giant_50k_payload_rejected(): 
    giant_text = "a" * 50_000 
    with pytest.raises(ValidationError) as exc_info: 
        TriageRequest(ticket_text=giant_text) 
    
    error_text = str(exc_info.value) 
    assert "ticket_text" in error_text 
    assert "15000" in error_text 
    assert "a" * 50 not in error_text 
    
    
    
# TEST 2: Refund request forces human approval (even if LLM says False)
def test_refund_request_forces_human_approval():
    analysis = ExtractedTicketAnalysis(
        category="refund_request",
        urgency="low",  # Not critical — checks refund rule alone
        summary="Customer wants money back for order.",
        suggested_reply="We are reviewing your refund request now.",
        confidence=0.92,
        requires_human_approval=False,  # Pretend the LLM got this wrong
    )

    assert analysis.requires_human_approval is True


# TEST 3: Critical urgency forces human approval (even on a normal category)
def test_critical_urgency_forces_human_approval():
    analysis = ExtractedTicketAnalysis(
        category="technical",  # Not a refund — checks critical rule alone
        urgency="critical",
        summary="Production checkout is completely down.",
        suggested_reply="Escalating this outage to our engineering team.",
        confidence=0.95,
        requires_human_approval=False,  # Pretend the LLM got this wrong
    )

    assert analysis.requires_human_approval is True


# TEST 4: Low-risk ticket stays False (proves we don't flip everything to True)
def test_low_risk_ticket_stays_false():
    analysis = ExtractedTicketAnalysis(
        category="general",
        urgency="low",
        summary="Customer asked for business hours.",
        suggested_reply="Our support team is open Monday to Friday.",
        confidence=0.88,
        requires_human_approval=False,
    )

    assert analysis.requires_human_approval is False

# TEST 5: Testing valid channels and malformed values 
@pytest.mark.parametrize("valid_channel", ["web","email","chat","api"])
def test_source_channel_accepts_valid_channels(valid_channel: str): 
    req = TriageRequest(
        ticket_text ="Need help checking my recent purchase.",
        source_channel= valid_channel, 
    )
    assert req.source_channel == valid_channel

@pytest.mark.parametrize("bad_channel",["carrier_pigeon", "EMAIL", "", "   ", 123, None])
def test_source_channel_rejects_malformed_values(bad_channel: object):
    with pytest.raises(ValidationError) as exc_info: 
        TriageRequest(
            ticket_text="Need help checking my recent purchase.", 
            source_channel=bad_channel, #type: ignore[arg-type] 
        )
    assert "source_channel" in str(exc_info.value)
    



































