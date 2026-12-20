from decimal import Decimal
import httpx
import pytest
from app.llm_client import generate_reply


@pytest.mark.asyncio
async def test_primary_fails_over_to_backup():
    primary_calls = 0

    def fake_internet(request: httpx.Request) -> httpx.Response:
        nonlocal primary_calls
        # Pretend Primary (Groq) is down and always returns 503
        if "groq.com" in str(request.url):
            primary_calls += 1
            return httpx.Response(503, text="Server busy")

        # Pretend Fallback (Gemini) answers cleanly
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Backup saved the day!"}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(fake_internet)) as fake_client:
        reply = await generate_reply([{"role": "user", "content": "Hello"}], client=fake_client)

    assert primary_calls == 3          # 1st try + 2 retries on Primary
    assert reply.used_fallback is True # Switched to Fallback!
    assert reply.text == "Backup saved the day!"
    assert reply.cost_usd > Decimal("0")



# TEST 2: What happens when the network/TCP connection itself breaks
@pytest.mark.asyncio
async def test_connect_error_fails_over_to_backup():
    primary_calls = 0

    def fake_internet(request: httpx.Request) -> httpx.Response:
        nonlocal primary_calls
        if "groq.com" in str(request.url):
            primary_calls += 1
            raise httpx.ConnectError("Connection reset", request=request)

        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Recovered from network drop!"}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 20},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(fake_internet)) as fake_client:
        reply = await generate_reply([{"role": "user", "content": "Hello"}], client=fake_client)

    assert primary_calls == 3
    assert reply.used_fallback is True
    assert reply.text == "Recovered from network drop!"




























