import asyncio
import random
from decimal import Decimal
import httpx
from pydantic import BaseModel
from app.config import settings


RETRY_CODES = {429, 500, 502, 503, 504}
shared_client = httpx.AsyncClient(
    timeout=httpx.Timeout(connect=5.0, read=20.0, write=5.0, pool=5.0)
)
PRICES = {
    "qwen/qwen3.8-27b": (Decimal("0.20"), Decimal("0.60")),
    "gemini-2.5-flash": (Decimal("0.15"), Decimal("0.60")),
}

def create_http_client() ->httpx.AsyncClient: 
    return httpx.AsyncClient(
        timeout= httpx.Timeout(
            connect= 5.0, 
            read=20.0, 
            write=5.0, 
            pool=5.0,
        )
    )
shared_client= create_http_client()
class LLMReply(BaseModel):
    text: str
    model: str
    used_fallback: bool
    prompt_tokens: int
    completion_tokens: int
    cost_usd: Decimal


async def _send_with_retry(  
    url: str,
    api_key: str,
    model: str,
    messages: list[dict], 
    client: httpx.AsyncClient,
    json_mode: bool = False
) -> dict:
    headers = {"Authorization": f"Bearer {api_key}"}
    payload = {"model": model, "messages": messages}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    

    for attempt in range(3):
        try:
            res = await client.post(
                f"{url.rstrip('/')}/chat/completions", 
                headers=headers,
                json=payload
            )
            if res.status_code == 200:
                return res.json()
            if res.status_code not in RETRY_CODES:
                res.raise_for_status()
        except httpx.TransportError:
            if attempt == 2:
                raise

        if attempt < 2:
            wait = (0.5 * (2**attempt)) + random.uniform(0.05, 0.2)
            await asyncio.sleep(wait)

    raise RuntimeError("LLM failed after 3 tries")


async def generate_reply(
    messages: list[dict], 
    client: httpx.AsyncClient = shared_client ,
    json_mode: bool = False,
) -> LLMReply:
    try:
        data = await _send_with_retry(
            settings.PRIMARY_LLM_BASE_URL,
            settings.PRIMARY_LLM_API_KEY.get_secret_value(),
            settings.PRIMARY_LLM_MODEL,
            messages,
            client,
        )
        model, used_fallback = settings.PRIMARY_LLM_MODEL, False
    except (RuntimeError, httpx.TransportError):
        data = await _send_with_retry(
            settings.FALLBACK_LLM_BASE_URL,
            settings.FALLBACK_LLM_API_KEY.get_secret_value(),
            settings.FALLBACK_LLM_MODEL,
            messages,
            client,
            json_mode=json_mode, 
        )
        model, used_fallback = settings.FALLBACK_LLM_MODEL, True

    in_tok = data.get("usage", {}).get("prompt_tokens", 0)
    out_tok = data.get("usage", {}).get("completion_tokens", 0)
    in_price, out_price = PRICES.get(model, (Decimal("0.20"), Decimal("0.60")))
    cost = (
        (Decimal(in_tok) * in_price + Decimal(out_tok) * out_price) / Decimal(1000000)
    ).quantize(Decimal("0.000001"))

    return LLMReply(
        text=data["choices"][0]["message"]["content"],
        model=model,
        used_fallback=used_fallback,
        prompt_tokens=in_tok,
        completion_tokens=out_tok,
        cost_usd=cost,
    )
















