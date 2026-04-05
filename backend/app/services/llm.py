import httpx
from ..config import settings

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Model routing: cheap models for high-volume tasks, strong models for synthesis.
# All models support tool calling via OpenRouter's OpenAI-compatible API.
MODEL_ROUTING = {
    # All tasks — Qwen3.6 Plus is free and supports tool calling
    "synthesis": "qwen/qwen3.6-plus:free",
    "extraction": "qwen/qwen3.6-plus:free",
    "summarization": "qwen/qwen3.6-plus:free",
    "research": "qwen/qwen3.6-plus:free",      # supports function calling
    "verification": "qwen/qwen3.6-plus:free",  # supports JSON structured output
}

_HEADERS = {
    "Content-Type": "application/json",
    "HTTP-Referer": "http://localhost:3000",
    "X-Title": "Meridian Research Engine",
}


def _auth_headers() -> dict:
    return {**_HEADERS, "Authorization": f"Bearer {settings.openrouter_api_key}"}


async def stream_completion(
    messages: list[dict],
    model: str = "synthesis",
):
    """
    Stream a chat completion from OpenRouter.
    Yields raw SSE data strings from the upstream API.
    """
    model_id = MODEL_ROUTING.get(model, model)

    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
        async with client.stream(
            "POST",
            f"{OPENROUTER_BASE_URL}/chat/completions",
            headers=_auth_headers(),
            json={
                "model": model_id,
                "messages": messages,
                "stream": True,
            },
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = line[6:]
                    if data.strip() == "[DONE]":
                        return
                    yield data


async def complete(
    messages: list[dict],
    model: str = "synthesis",
) -> str:
    """Non-streaming completion. Returns the full response text."""
    model_id = MODEL_ROUTING.get(model, model)

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{OPENROUTER_BASE_URL}/chat/completions",
            headers=_auth_headers(),
            json={"model": model_id, "messages": messages},
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


async def complete_with_tools(
    messages: list[dict],
    tools: list[dict],
    model: str = "research",
) -> dict:
    """
    Call OpenRouter with tool definitions (function calling).
    Returns the assistant message dict, which may contain 'tool_calls'.
    Uses OpenAI-compatible tool calling format supported by OpenRouter.
    """
    model_id = MODEL_ROUTING.get(model, model)

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{OPENROUTER_BASE_URL}/chat/completions",
            headers=_auth_headers(),
            json={
                "model": model_id,
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto",
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]
