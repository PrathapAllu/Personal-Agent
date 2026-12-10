"""FastAPI layer connecting the ChatDoc Angular client to this agent.

Run from the Personal-Agent repo root:
    python -m uvicorn app.api:app --reload --port 8000

Endpoints:
    GET  /health          liveness probe for the UI/devs
    POST /api/chat        one-shot question -> full answer (simple contract)
    POST /api/chat/stream Server-Sent Events token stream (ChatGPT-style)

Design notes (enterprise habits):
- This module is a THIN adapter: it validates input, calls the existing
  agent service functions, and shapes output. No agent/RAG/sales logic lives
  here, so the CLI (`app.main`) and API share one brain.
- Errors are structured: validation -> 422 (FastAPI), agent failure -> 502
  on the one-shot endpoint, or an SSE `error` event on the stream endpoint
  (the HTTP status is already 200 by the time tokens start flowing).
"""
import json
from collections.abc import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.agent import run_agent, run_agent_stream
from app.schemas import ChatRequest, ChatResponse, HealthResponse

app = FastAPI(title="Sales Insights AI API")

# The Angular dev server runs on :4200 in the separate ChatDoc repo.
# In production this list would come from configuration (deployed UI origin).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200", "http://127.0.0.1:4200"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def _sse(payload: dict) -> str:
    """One Server-Sent Event frame: `data: <json>` + blank line."""
    return f"data: {json.dumps(payload)}\n\n"


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """One-shot chat: wait for the full answer, then return it.

    Sync `def` endpoint: FastAPI runs it in a threadpool, so the blocking
    agent call does not stall the event loop.
    """
    answer = run_agent(request.question, thread_id=request.thread_id)
    if answer.startswith("Agent error:"):
        raise HTTPException(status_code=502, detail=answer)
    return ChatResponse(answer=answer, thread_id=request.thread_id)


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest) -> StreamingResponse:
    """Streaming chat as Server-Sent Events.

    Event flow: meta -> token* -> done   (or meta -> token* -> error)
    The client (fetch + ReadableStream) appends each `token` live and
    aborts the fetch when the user presses Stop.
    """

    async def event_generator() -> AsyncGenerator[str, None]:
        yield _sse({"type": "meta", "threadId": request.thread_id})
        try:
            async for token in run_agent_stream(
                request.question, thread_id=request.thread_id
            ):
                yield _sse({"type": "token", "text": token})
            yield _sse({"type": "done", "threadId": request.thread_id})
        except Exception as exc:  # send a clean event, never a stack trace
            yield _sse({"type": "error", "message": f"Agent error: {exc}"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disable proxy buffering (nginx)
        },
    )
