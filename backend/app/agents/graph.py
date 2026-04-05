"""
LangGraph research pipeline.

State machine:
  START → research → synthesize → verify ─► (score ≥ 80 or max retries) → END
                          ▲                │
                          └── revise ◄─────┘  (score < 80, up to 2 retries)

Each node publishes events to Redis pub/sub so the SSE endpoint can stream
real-time agent activity to the frontend.
"""

import json
import asyncio
from typing import TypedDict, Annotated
import operator

from langgraph.graph import StateGraph, END
from langchain_core.runnables import RunnableConfig

from ..services.llm import complete_with_tools, complete
from ..services.retriever import retrieve_relevant_chunks
from .tools.search import web_search
from .tools.scrape import scrape_url


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

class ResearchState(TypedDict):
    task_id: str
    query: str
    findings: list            # [{finding, source_url, confidence}]
    report: str
    sources: list             # [{url, finding}]
    faithfulness: float
    relevance: float
    issues: list
    revision_count: int
    agent_trace: Annotated[list, operator.add]  # accumulates across all nodes


# ---------------------------------------------------------------------------
# Tool definitions (OpenAI function-calling format, supported by OpenRouter)
# ---------------------------------------------------------------------------

RESEARCH_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web for current information. Returns titles, URLs, and snippets.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query"}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "scrape_url",
            "description": "Fetch and extract the main text content from a URL.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The URL to scrape"}
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_finding",
            "description": "Save an important finding with its source URL for the synthesizer to use.",
            "parameters": {
                "type": "object",
                "properties": {
                    "finding": {"type": "string", "description": "The key fact or finding"},
                    "source_url": {"type": "string", "description": "The URL this came from"},
                    "confidence": {
                        "type": "string",
                        "enum": ["high", "medium", "low"],
                        "description": "How confident you are in this finding",
                    },
                },
                "required": ["finding", "source_url", "confidence"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish_research",
            "description": "Call this when you have gathered enough information to answer the query.",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string", "description": "Brief summary of what was found"}
                },
                "required": ["summary"],
            },
        },
    },
]

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

RESEARCH_SYSTEM_PROMPT = """You are a research agent. Your job is to find accurate, relevant information to answer a research question.

Use your tools strategically:
1. Start with web_search to find relevant sources
2. Use scrape_url to read the most promising pages in full
3. Use save_finding to record key facts with their source URLs
4. Call finish_research when you have enough information (typically 3–6 findings)

Be thorough but efficient. Focus on quality over quantity."""

SYNTHESIS_PROMPT = """You are a research synthesizer. Write a comprehensive, well-structured research report.

Research Question: {query}

Web Research Findings:
{findings}

Relevant Document Context (from uploaded PDFs):
{doc_context}

{revision_note}

Instructions:
- Directly answer the research question
- Cite sources using [Source: URL] inline
- Organize with clear sections and headers
- Distinguish between high and low confidence claims
- Be specific and concrete, not vague

Write the report now:"""

VERIFICATION_PROMPT = """You are a fact-checking editor. Score this research report.

Research Question: {query}

Report:
{report}

Source URLs used:
{sources}

Score on two dimensions (0–100):
- FAITHFULNESS: Do all claims trace back to the listed sources? (100 = fully supported, 0 = fabricated)
- RELEVANCE: Does the report answer the original question? (100 = completely, 0 = off-topic)

Respond ONLY with valid JSON, nothing else:
{{"faithfulness": <int 0-100>, "relevance": <int 0-100>, "issues": ["<specific issue>", ...]}}"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _publish(redis_client, task_id: str, event: dict) -> None:
    await redis_client.publish(f"task:{task_id}", json.dumps(event))


async def _run_sync(fn, *args):
    """Run a blocking function in a thread pool."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, fn, *args)


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------

async def research_node(state: ResearchState, config: RunnableConfig) -> dict:
    """
    Research Agent: autonomously searches the web, scrapes pages, and records
    findings using tool calls. The LLM decides what to search and when to stop.
    """
    redis_client = config["configurable"]["redis_client"]
    task_id = state["task_id"]

    await _publish(redis_client, task_id, {
        "type": "agent_thinking",
        "agent": "researcher",
        "message": f"Starting research on: {state['query']}",
    })

    messages = [
        {"role": "system", "content": RESEARCH_SYSTEM_PROMPT},
        {"role": "user", "content": f"Research question: {state['query']}"},
    ]
    findings = []
    trace = []

    for _ in range(10):  # max 10 tool-call rounds
        response = await complete_with_tools(messages, RESEARCH_TOOLS, model="research")

        if not response.get("tool_calls"):
            # Model responded with text instead of a tool call — it's done.
            break

        # Append assistant message (may have null content with tool_calls)
        messages.append({
            "role": "assistant",
            "content": response.get("content"),
            "tool_calls": response["tool_calls"],
        })

        done = False
        for tc in response["tool_calls"]:
            fn_name = tc["function"]["name"]
            fn_args = json.loads(tc["function"]["arguments"])

            await _publish(redis_client, task_id, {
                "type": "tool_call",
                "agent": "researcher",
                "tool": fn_name,
                "input": fn_args,
            })

            # Execute the tool
            if fn_name == "web_search":
                result = await _run_sync(web_search, fn_args["query"])
            elif fn_name == "scrape_url":
                result = await _run_sync(scrape_url, fn_args["url"])
            elif fn_name == "save_finding":
                findings.append(fn_args)
                result = "Finding saved."
            elif fn_name == "finish_research":
                result = "Research complete."
                done = True
            else:
                result = f"Unknown tool: {fn_name}"

            trace.append({
                "tool": fn_name,
                "args": fn_args,
                "result_preview": str(result)[:200],
            })

            await _publish(redis_client, task_id, {
                "type": "tool_result",
                "agent": "researcher",
                "tool": fn_name,
                "result_count": 1,
            })

            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": str(result)[:2000],
            })

        if done:
            break

    await _publish(redis_client, task_id, {
        "type": "state_transition",
        "from": "research",
        "to": "synthesize",
        "findings_count": len(findings),
    })

    return {"findings": findings, "agent_trace": trace}


async def synthesize_node(state: ResearchState, config: RunnableConfig) -> dict:
    """
    Synthesizer Agent: queries uploaded documents via RAG, combines with web
    findings, and writes a structured research report.
    """
    redis_client = config["configurable"]["redis_client"]
    db = config["configurable"]["db"]
    task_id = state["task_id"]

    await _publish(redis_client, task_id, {
        "type": "agent_thinking",
        "agent": "synthesizer",
        "message": "Retrieving relevant document context via RAG...",
    })

    # RAG retrieval from uploaded PDFs
    chunks = await retrieve_relevant_chunks(db, state["query"], top_k=5)
    doc_context = (
        "\n\n".join(
            f"[{c['filename']}, p.{c['metadata'].get('page', '?')}]: {c['content']}"
            for c in chunks
        )
        if chunks
        else "No documents uploaded."
    )

    # Format web findings
    findings_text = (
        "\n\n".join(
            f"({f.get('confidence', 'medium')} confidence) {f['finding']}\nSource: {f['source_url']}"
            for f in state["findings"]
        )
        if state["findings"]
        else "No web findings available."
    )

    # Add revision feedback if this is a retry
    revision_note = ""
    if state.get("revision_count", 0) > 0 and state.get("issues"):
        issues_text = "\n".join(f"  - {i}" for i in state["issues"])
        revision_note = f"REVISION REQUIRED — fix these issues from the previous attempt:\n{issues_text}"

    await _publish(redis_client, task_id, {
        "type": "agent_thinking",
        "agent": "synthesizer",
        "message": "Writing research report...",
    })

    prompt = SYNTHESIS_PROMPT.format(
        query=state["query"],
        findings=findings_text,
        doc_context=doc_context,
        revision_note=revision_note,
    )

    report = await complete([{"role": "user", "content": prompt}], model="synthesis")

    sources = [
        {"url": f["source_url"], "finding": f["finding"][:120]}
        for f in state["findings"]
    ]

    await _publish(redis_client, task_id, {
        "type": "report_chunk",
        "content": report,
    })

    await _publish(redis_client, task_id, {
        "type": "state_transition",
        "from": "synthesize",
        "to": "verify",
    })

    return {"report": report, "sources": sources, "agent_trace": []}


async def verify_node(state: ResearchState, config: RunnableConfig) -> dict:
    """
    Verifier: deterministic grading step (not an agent). Scores the report for
    faithfulness and relevance using structured JSON output from a cheap model.
    """
    redis_client = config["configurable"]["redis_client"]
    task_id = state["task_id"]

    await _publish(redis_client, task_id, {
        "type": "agent_thinking",
        "agent": "verifier",
        "message": "Scoring report for faithfulness and relevance...",
    })

    sources_text = "\n".join(f"- {s['url']}" for s in state["sources"][:10])

    prompt = VERIFICATION_PROMPT.format(
        query=state["query"],
        report=state["report"][:4000],
        sources=sources_text or "No sources listed.",
    )

    raw = await complete([{"role": "user", "content": prompt}], model="verification")

    # Parse JSON — strip markdown fences if the model wraps it
    try:
        raw_clean = raw.strip()
        if raw_clean.startswith("```"):
            raw_clean = raw_clean.split("\n", 1)[1].rsplit("```", 1)[0]
        scores = json.loads(raw_clean)
        faithfulness = float(scores.get("faithfulness", 70))
        relevance = float(scores.get("relevance", 70))
        issues = scores.get("issues", [])
    except (json.JSONDecodeError, KeyError, ValueError):
        faithfulness = 75.0
        relevance = 75.0
        issues = ["Could not parse verification scores."]

    passed = faithfulness >= 80 and relevance >= 80

    await _publish(redis_client, task_id, {
        "type": "verification",
        "faithfulness": faithfulness,
        "relevance": relevance,
        "passed": passed,
        "issues": issues,
    })

    return {
        "faithfulness": faithfulness,
        "relevance": relevance,
        "issues": issues,
        "agent_trace": [{
            "step": "verification",
            "faithfulness": faithfulness,
            "relevance": relevance,
            "passed": passed,
        }],
    }


async def revise_node(state: ResearchState, config: RunnableConfig) -> dict:
    """Increments the revision counter before looping back to synthesize."""
    redis_client = config["configurable"]["redis_client"]
    task_id = state["task_id"]
    new_count = state.get("revision_count", 0) + 1

    await _publish(redis_client, task_id, {
        "type": "agent_thinking",
        "agent": "synthesizer",
        "message": f"Revising report... attempt {new_count}/2",
    })

    return {"revision_count": new_count, "agent_trace": []}


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------

def should_continue(state: ResearchState) -> str:
    """Deliver if scores pass or max retries reached; otherwise revise."""
    passed = state["faithfulness"] >= 80 and state["relevance"] >= 80
    if passed or state.get("revision_count", 0) >= 2:
        return "deliver"
    return "revise"


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------

def build_graph():
    graph = StateGraph(ResearchState)

    graph.add_node("research", research_node)
    graph.add_node("synthesize", synthesize_node)
    graph.add_node("verify", verify_node)
    graph.add_node("revise", revise_node)

    graph.set_entry_point("research")
    graph.add_edge("research", "synthesize")
    graph.add_edge("synthesize", "verify")
    graph.add_conditional_edges(
        "verify",
        should_continue,
        {"deliver": END, "revise": "revise"},
    )
    graph.add_edge("revise", "synthesize")

    return graph.compile()


# Compiled singleton — imported by the worker
research_graph = build_graph()
