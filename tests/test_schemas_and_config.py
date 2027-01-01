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
    

















































