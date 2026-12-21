"""LangGraph agent with tool calling.

Wraps sales read-only functions and document search as LangChain tools,
then builds a ReAct agent backed by LangGraph with a MemorySaver checkpointer
for per-thread session isolation. Includes bounded tool-call iterations
and explicit error handling.
"""
import asyncio
import time
from typing import AsyncGenerator, Optional

from langchain_core.messages import AIMessageChunk, SystemMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langgraph.checkpoint.memory import MemorySaver

from app.config import CHAT_MODEL, KILO_API_KEY, KILO_BASE_URL
from app.input_processor import ProcessedInput, build_system_prompt_hint, process_input
from app.mcp.client import get_order_count_mcp, get_sales_total_mcp
from app.rag import answer

# Agent execution limits
MAX_TOOL_STEPS = 10


@tool
def search_documents(query: str) -> str:
    """Search the user's uploaded documents (invoices, policies, etc.) and return a cited answer.

    Use this for questions about invoice line items, totals, payment terms, return policies,
    or any document content. Returns the answer with source filename and page citations.
    """
    ans, chunks = answer(query)
    if chunks:
        sources = []
        seen = set()
        for c in chunks:
            key = (c["source"], c["page"])
            if key in seen:
                continue
            seen.add(key)
            sources.append(f"{c['source']} (page {c['page']})")
        source_list = "; ".join(sources)
        return f"{ans}\nSources: {source_list}"
    return ans


@tool
def get_order_count(
    status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> int:
    """Count orders matching optional filters (via MCP server).

    Args:
        status: Order status filter (pending, shipped, delivered, processing, cancelled).
        start_date: Inclusive start date (YYYY-MM-DD).
        end_date: Inclusive end date (YYYY-MM-DD).
    """
    return get_order_count_mcp(status=status, start_date=start_date, end_date=end_date)


@tool
def get_sales_total(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Get total sales amount within an optional date range (via MCP server).

    Args:
        start_date: Inclusive start date (YYYY-MM-DD).
        end_date: Inclusive end date (YYYY-MM-DD).
    """
    return get_sales_total_mcp(start_date=start_date, end_date=end_date)


TOOLS = [search_documents, get_order_count, get_sales_total]

_memory = MemorySaver()

_BASE_SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions about sales orders and uploaded documents. "
    "Use search_documents for document questions (invoices, policies, etc.). "
    "Use get_order_count and get_sales_total for sales questions. "
    "Always include source citations when using search_documents. "
    "If you cannot find the answer, say so. Do not invent facts."
)

_agent = create_agent(
    model=ChatOpenAI(
        model=CHAT_MODEL,
        api_key=KILO_API_KEY,
        base_url=KILO_BASE_URL,
        temperature=0,
    ),
    tools=TOOLS,
    checkpointer=_memory,
    system_prompt=_BASE_SYSTEM_PROMPT,
)


def _content_text(content) -> str:
    """Normalize LangChain message content (str or list of blocks) to plain text."""
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                parts.append(block.get("text", ""))
            else:
                parts.append(str(block))
        return "".join(parts)
    return str(content)


def run_agent(
    question: str,
    thread_id: str = "default",
    processed_input: Optional[ProcessedInput] = None,
) -> str:
    """Run the agent with a given question and thread/session ID.

    Args:
        question: User's natural language question.
        thread_id: Unique session ID for conversation isolation.
        processed_input: Optional result from :func:`app.input_processor.process_input`.
            When provided, the redacted query is sent to the model and an intent
            hint is prepended to the system prompt.

    Returns:
        The agent's final answer string.
    """
    # Use redacted query when available; otherwise the raw question.
    user_query = processed_input.redacted_query if processed_input else question

    # Build per-call system prompt: base + optional input-layer hint.
    system_prompt = _BASE_SYSTEM_PROMPT
    if processed_input is not None:
        hint = build_system_prompt_hint(processed_input)
        system_prompt = f"{_BASE_SYSTEM_PROMPT}\n\n{hint}"

    config = {"configurable": {"thread_id": thread_id}}
    last_exc = None
    # Retry a few times on transient API errors (e.g. 429 rate limit) before
    # falling back to the designed error message; matches the retry behavior
    # already used by rag._chat for document queries.
    for attempt in range(3):
        try:
            result = _agent.invoke(
                {
                    "messages": [
                        SystemMessage(content=system_prompt),
                        ("user", user_query),
                    ]
                },
                config=config,
            )
            last_msg = result["messages"][-1]
            content = last_msg.content if hasattr(last_msg, "content") else str(last_msg)
            return _content_text(content)
        except Exception as exc:  # transient API errors
            last_exc = exc
            time.sleep(1.5 * (attempt + 1))
    return f"Agent error: {last_exc}"


async def run_agent_stream(
    question: str,
    thread_id: str = "default",
    processed_input: Optional[ProcessedInput] = None,
) -> AsyncGenerator[str, None]:
    """Stream the agent's answer token-by-token (used by the SSE API endpoint).

    LangGraph ``stream_mode="messages"`` yields every message chunk produced
    during the run, including tool-call/tool-result messages. We only forward
    AIMessageChunk text so the client sees the assistant's words appear live,
    exactly like ChatGPT, without leaking raw tool outputs.

    Retry policy mirrors run_agent(), with one streaming-specific rule: we may
    retry only if nothing has been sent yet. Retrying mid-stream would repeat
    text the user already saw, so once tokens flow, errors propagate instead.
    """
    user_query = processed_input.redacted_query if processed_input else question

    system_prompt = _BASE_SYSTEM_PROMPT
    if processed_input is not None:
        hint = build_system_prompt_hint(processed_input)
        system_prompt = f"{_BASE_SYSTEM_PROMPT}\n\n{hint}"

    config = {"configurable": {"thread_id": thread_id}}
    last_exc: Exception | None = None

    for attempt in range(3):
        yielded = False
        try:
            async for chunk, _metadata in _agent.astream(
                {
                    "messages": [
                        SystemMessage(content=system_prompt),
                        ("user", user_query),
                    ]
                },
                config=config,
                stream_mode="messages",
            ):
                if not isinstance(chunk, AIMessageChunk):
                    continue
                text = _content_text(getattr(chunk, "content", ""))
                if text:
                    yielded = True
                    yield text
            return
        except Exception as exc:  # transient API errors (429/5xx/404 router)
            if yielded:
                raise
            last_exc = exc
            await asyncio.sleep(1.5 * (attempt + 1))

    raise last_exc if last_exc is not None else RuntimeError("agent stream failed")