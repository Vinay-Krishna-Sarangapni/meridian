import httpx
from bs4 import BeautifulSoup

MAX_CHARS = 3000


def scrape_url(url: str) -> str:
    """
    Fetch and extract the main text content from a URL.
    Strips nav/footer/script noise and truncates to MAX_CHARS.
    Runs synchronously — call via run_in_executor from async code.
    """
    try:
        with httpx.Client(
            timeout=15.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; Meridian/1.0)"},
        ) as client:
            r = client.get(url)
            r.raise_for_status()

        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        text = soup.get_text(separator="\n", strip=True)
        return text[:MAX_CHARS] if len(text) > MAX_CHARS else text
    except Exception as e:
        return f"Failed to scrape {url}: {e}"
