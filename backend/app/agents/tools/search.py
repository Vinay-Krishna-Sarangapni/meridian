from duckduckgo_search import DDGS


def web_search(query: str) -> str:
    """
    Search the web via DuckDuckGo (free, no API key).
    Returns titles, URLs, and snippets for the top results.
    Runs synchronously — call via run_in_executor from async code.
    """
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
        if not results:
            return "No results found."
        lines = []
        for r in results:
            lines.append(
                f"Title: {r['title']}\nURL: {r['href']}\nSnippet: {r['body']}"
            )
        return "\n\n".join(lines)
    except Exception as e:
        return f"Search failed: {e}"
