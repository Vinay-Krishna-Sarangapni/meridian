import httpx
from ..config import settings

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Model routing: use cheap models for simple tasks, strong models for synthesis
MODEL_ROUTING = {
    "synthesis": "anthropic/claude-3-haiku",
    "extraction": "google/gemini-flash-1.5",
    "summarization": "meta-llama/llama-3.1-70b-instruct:free",
}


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
            headers={
                "Authorization": f"Bearer {settings.openrouter_api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "Meridian Research Engine",
            },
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
            headers={
                "Authorization": f"Bearer {settings.openrouter_api_key}",
                "Content-Type": "application/json",
            },
            json={"model": model_id, "messages": messages},
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
