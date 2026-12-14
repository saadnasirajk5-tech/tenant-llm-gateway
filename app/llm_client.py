# WHAT: Imports Python's built-in asynchronous engine.
# WHY: Lets us pause (await asyncio.sleep) during retries without freezing the server for other users.
import asyncio

# WHAT: Imports Python's random number generator.
# WHY: Adds tiny random "jitter" delays so hundreds of failed requests don't retry at the exact same millisecond.
import random

# WHAT: Imports exact base-10 decimal math.
# WHY: Never use Python 'float' for money! Float has rounding bugs (0.1 + 0.2 = 0.30000000000000004), while Decimal is 100% exact.
from decimal import Decimal

# WHAT: Imports our modern async HTTP library.
# WHY: Lets us call Groq and Gemini APIs non-blockingly (unlike requests.post(), which freezes FastAPI).
import httpx

# WHAT: Imports Pydantic's BaseModel.
# WHY: Lets us define a clean, type-checked "receipt" object (LLMReply) for the final response.
from pydantic import BaseModel

# WHAT: Imports our validated .env settings from app/config.py.
# WHY: Gives us safe access to our API keys, base URLs, and model names.
from app.config import settings

# WHAT: A Python set of HTTP status codes that represent temporary hiccups (429 = Rate Limit, 500-504 = Server busy/down).
# WHY: Sets give instant lookup, and we ONLY retry temporary errors—never permanent bugs like 400 (bad JSON) or 401 (wrong API key).
RETRY_CODES = {429, 500, 502, 503, 504}

# WHAT: Creates ONE single shared AsyncClient across the whole application with 4 separate timeout limits.
# WHY: Reuses open network connections (connection pooling) instead of wasting time reconnecting on every request.
#      Timeouts: 5s to connect, 20s to wait for AI tokens to generate, 5s to upload our prompt, 5s to grab a free connection.
shared_client = httpx.AsyncClient(
    timeout=httpx.Timeout(connect=5.0, read=20.0, write=5.0, pool=5.0)
)

# WHAT: A dictionary storing (input_token_price, output_token_price) per 1,000,000 tokens using Decimal strings.
# WHY: Lets us calculate exact billing costs for whichever model ends up answering the user.
PRICES = {
    "qwen/qwen3.8-27b": (Decimal("0.20"), Decimal("0.60")),
    "gemini-2.5-flash": (Decimal("0.15"), Decimal("0.60")),
}


# WHAT: Defines the structured data shape returned whenever generate_reply() finishes.
# WHY: Guarantees every caller gets the exact same clean fields (reply text, model used, fallback flag, tokens, and USD cost).
class LLMReply(BaseModel):
    text: str               # The actual answer written by the AI
    model: str              # Which model answered (Primary or Fallback)
    used_fallback: bool     # True if Primary crashed and Fallback saved the day; otherwise False
    prompt_tokens: int      # Number of tokens in the user's input prompt
    completion_tokens: int  # Number of tokens in the AI's generated answer
    cost_usd: Decimal       # Exact dollar cost of this request


# WHAT: An async helper function (leading '_' means internal helper) that calls ONE AI provider with retry protection.
# WHY: Keeps retry logic in one clean place so we can reuse it for both Primary and Fallback.
async def _send_with_retry(
    url: str, api_key: str, model: str, messages: list[dict], client: httpx.AsyncClient
) -> dict:
    # WHAT: Builds the HTTP Authorization header using Bearer token format.
    # WHY: Both Groq and Gemini's OpenAI-compatible endpoints require your API key in this header.
    headers = {"Authorization": f"Bearer {api_key}"}

    # WHAT: Builds the JSON request body containing the model name and chat messages.
    # WHY: This is the standard chat completions format expected by LLM APIs.
    payload = {"model": model, "messages": messages}

    # WHAT: Loops 3 times total -> attempt 0 (initial try), attempt 1 (Retry #1), attempt 2 (Retry #2).
    # WHY: Gives temporary network/server glitches 2 extra chances to recover before giving up.
    for attempt in range(3):
        # WHAT: Starts a protected block to catch network timeouts cleanly.
        # WHY: Prevents a slow server from crashing our entire gateway with an unhandled exception.
        try:
            # WHAT: Sends the async HTTP POST request to /chat/completions.
            # WHY: 'await' lets FastAPI handle other users while waiting; .rstrip('/') removes any accidental trailing slash in the URL.
            res = await client.post(
                f"{url.rstrip('/')}/chat/completions", headers=headers, json=payload
            )

            # WHAT: Checks if the AI provider returned HTTP 200 OK.
            # WHY: 200 means success! We immediately parse the JSON response and exit the function.
            if res.status_code == 200:
                return res.json()

            # WHAT: Checks if the error code is NOT in our temporary retry list (e.g., 400 Bad Request or 401 Unauthorized).
            # WHY: Retrying a wrong API key or malformed prompt will fail every single time, so raise_for_status() stops immediately!
            if res.status_code not in RETRY_CODES:
                res.raise_for_status()

        # WHAT: Catches cases where the LLM took longer than our timeout (e.g., >20s to respond).
        # WHY: Timeouts are temporary hiccups—we want to retry them instead of crashing right away.
        except httpx.TimeoutException:
            # WHAT: If we are already on the final try (attempt 2), re-raise the timeout error.
            # WHY: No retries left—let generate_reply() catch this and switch to Fallback.
            if attempt == 2:
                raise

        # WHAT: Checks if we still have retries left (only sleep after attempt 0 and attempt 1).
        # WHY: No point wasting time sleeping after attempt 2, because the loop is about to end anyway!
        if attempt < 2:
            # WHAT: Calculates exponential backoff (0.5s on try 1, 1.0s on try 2) PLUS random jitter (0.05s to 0.2s).
            # WHY: Backing off gives a struggling server time to recover, and random jitter prevents traffic spikes.
            wait = (0.5 * (2**attempt)) + random.uniform(0.05, 0.2)

            # WHAT: Pauses ONLY this specific request for 'wait' seconds.
            # WHY: Uses async sleep so other users' requests keep running smoothly in the background.
            await asyncio.sleep(wait)

    # WHAT: Raises a RuntimeError if all 3 attempts failed with 429/500/502/503/504 errors.
    # WHY: Signals generate_reply() that Primary is down and it's time to fail over to Backup!
    raise RuntimeError("LLM failed after 3 tries")


# WHAT: The main public function our gateway calls to get an AI response with automatic Primary -> Fallback failover.
# WHY: Defaults to 'shared_client' in production, while allowing tests to pass in a fake MockTransport client.
async def generate_reply(
    messages: list[dict], client: httpx.AsyncClient = shared_client
) -> LLMReply:
    # WHAT: First, try getting an answer from the PRIMARY LLM (Groq).
    # WHY: Primary is our preferred fast/cheap model under normal conditions.
    try:
        # WHAT: Calls _send_with_retry using Primary's URL, unwrapped secret key, and model name.
        # WHY: .get_secret_value() unlocks the SecretStr key at the last possible moment.
        data = await _send_with_retry(
            settings.PRIMARY_LLM_BASE_URL,
            settings.PRIMARY_LLM_API_KEY.get_secret_value(),
            settings.PRIMARY_LLM_MODEL,
            messages,
            client,
        )
        # WHAT: Records that Primary succeeded and Fallback was NOT needed.
        # WHY: We need the exact model name for billing and used_fallback=False for analytics/logs.
        model, used_fallback = settings.PRIMARY_LLM_MODEL, False

    # WHAT: Catches failure ONLY when Primary exhausted all retries (RuntimeError) or timed out (TimeoutException).
    # WHY: Automatically triggers failover to our Backup LLM (Gemini) so the user still gets an answer!
    #      (Note: 400/401 HTTPStatusErrors are NOT caught here—developer bugs fail loudly as they should.)
    except (RuntimeError, httpx.TimeoutException):
        # WHAT: Sends the exact same chat messages to the FALLBACK LLM (Gemini).
        # WHY: Seamless backup takeover—the user never notices Primary went down.
        data = await _send_with_retry(
            settings.FALLBACK_LLM_BASE_URL,
            settings.FALLBACK_LLM_API_KEY.get_secret_value(),
            settings.FALLBACK_LLM_MODEL,
            messages,
            client,
        )
        # WHAT: Updates 'model' to the Fallback model name and sets used_fallback = True.
        # WHY: Ensures billing uses Gemini's token rates and logs record that a failover occurred.
        model, used_fallback = settings.FALLBACK_LLM_MODEL, True

    # WHAT: Safely grabs prompt_tokens (input) and completion_tokens (output) from the JSON response.
    # WHY: Using .get(..., 0) prevents a crash if an API ever omits the 'usage' field.
    in_tok = data.get("usage", {}).get("prompt_tokens", 0)
    out_tok = data.get("usage", {}).get("completion_tokens", 0)

    # WHAT: Looks up the (input_price, output_price) per 1M tokens for whichever model actually answered.
    # WHY: Falls back to ($0.20, $0.60) if you swap in a different model name in .env later.
    in_price, out_price = PRICES.get(model, (Decimal("0.20"), Decimal("0.60")))

    # WHAT: Computes exact USD cost using Decimal and rounds to 6 decimal places (.quantize).
    # WHY: Gives clean, exact micro-dollar precision (e.g., Decimal('0.000145')) ready for PostgreSQL storage.
    cost = (
        (Decimal(in_tok) * in_price + Decimal(out_tok) * out_price) / Decimal("1000000")
    ).quantize(Decimal("0.000001"))

    # WHAT: Extracts the AI's reply text from choices[0].message.content and returns the complete LLMReply receipt.
    # WHY: Gives the rest of our FastAPI app a clean, validated object with zero raw JSON mess.
    return LLMReply(
        text=data["choices"][0]["message"]["content"],
        model=model,
        used_fallback=used_fallback,
        prompt_tokens=in_tok,
        completion_tokens=out_tok,
        cost_usd=cost,
    )




























