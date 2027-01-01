import pytest
from pydantic import ValidationError

from app.schemas import (
    ExtractedTicketAnalysis,
    SourceChannel,
    TriageRequest,
)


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


@pytest.mark.parametrize("valid_channel", ["web", "email", "chat", "api"])
def test_source_channel_accepts_valid_channels(valid_channel: SourceChannel):
    req = TriageRequest(
        ticket_text="Need help checking my recent purchase.",
        source_channel=valid_channel,
    )
    assert req.source_channel == valid_channel


@pytest.mark.parametrize("bad_channel", ["carrier_pigeon", "EMAIL", "", "   ", 123, None])
def test_source_channel_rejects_malformed_values(bad_channel: object):
    with pytest.raises(ValidationError) as exc_info:
        TriageRequest(
            ticket_text="Need help checking my recent purchase.",
            source_channel=bad_channel,  # type: ignore[arg-type]
        )
    assert "source_channel" in str(exc_info.value)
    

# TEST NO 6: Rejecting <10 chars ticket test and accepting >10 
@pytest.mark.parametrize(
    "short_text", 
     ["", "hi", "123456789", "            ", "   help   "],
)
def test_short_ticket_text_rejected(short_text: str): 
    with pytest.raises(ValidationError) as exc_info: 
        TriageRequest(ticket_text=short_text) 
    error_text = str(exc_info.value) 
    assert "ticket_text" in error_text 
    assert "10" in error_text 
    

def test_exact_10_char_ticket_accepted():
    req = TriageRequest(ticket_text="1234567890")
    assert req.ticket_text == "1234567890"



# Test No 7: Order ID Validator 
@pytest.mark.parametrize(
    "valid_id, expected",
    [
        (None, None),
        ("ORD-1234", "ORD-1234"),
        ("ord-987654", "ORD-987654"),
        ("  ORD-123456789012  ", "ORD-123456789012"),],)
def test_order_id_validator_accepts_valid_values(
    valid_id:str |None , expected:str | None):
    req = TriageRequest(
            ticket_text="Need help checking my recent purchase.",
            order_id=valid_id,)
    assert req.order_id == expected 
    
@pytest.mark.parametrize(
    "bad_id",
    [
        "",
        "12345",
        "INV-12345",
        "ORD-123",
        "ORD-1234567890123",
        "ORD-12AB",
        "ORD-12345; DROP TABLE",],) 
def test_order_id_validator_rejects_bad_format(bad_id: str):
    with pytest.raises(ValidationError) as exc_info:
        TriageRequest(
            ticket_text="Need help checking my recent purchase.",
            order_id=bad_id,
        )
    assert "order_id" in str(exc_info.value)

    
    
    
    
    
# Test No 8: testing normalize_labels on ExtractedTicketAnalysis
@pytest.mark.parametrize(
    "raw_cat, raw_urg, expected_cat, expected_urg",
    [   ("  BILLING  ", "  LOW ", "billing", "low"),
        ("General", "Medium", "general", "medium"),
        ("  REFUND_REQUEST ", "  CRITICAL  ", "refund_request", "critical"),],)

def test_labels_normalized_accepts_messy_values(
    raw_cat: str, raw_urg: str, expected_cat: str, expected_urg: str
):
    analysis = ExtractedTicketAnalysis(
        category=raw_cat,
        urgency=raw_urg,
        summary="Customer wants money back for order.",
        suggested_reply="We are reviewing your refund request now.",
        confidence=0.92,
        requires_human_approval=False,  # Pretend the LLM got this wrong
    )
    assert analysis.category == expected_cat
    assert analysis.urgency == expected_urg
   
    if expected_cat == "refund_request" or expected_urg == "critical":
        assert analysis.requires_human_approval is True



# TEST NO 9 : Rejecting invalid values 
@pytest.mark.parametrize(
    "category",
    ["spam", "", "   ", 123, None],
)
def test_labels_rejects_invalid_values(category):
    with pytest.raises(ValidationError) as exc_info:
        ExtractedTicketAnalysis(
            category=category,
            urgency="low",
            summary="Customer wants money back for order.",
            suggested_reply="We are reviewing your request now.",
            confidence=0.92,
            requires_human_approval=False,
        )
    assert "category" in str(exc_info.value)



















