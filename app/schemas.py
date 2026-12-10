"""API contract for the ChatDoc Angular client.

Keep these in sync with the client models in ChatDoc:
`src/app/models/chat-api.models.ts`. The client never imports Python code;
this HTTP/JSON contract IS the integration point between the two repos.
"""
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    # Maps to the LangGraph checkpointer thread_id -> per-session memory.
    thread_id: str = Field(default="default", min_length=1, max_length=128)


class ChatResponse(BaseModel):
    answer: str
    thread_id: str


class HealthResponse(BaseModel):
    status: str

class UploadResponse(BaseModel):
    filename: str
    chunks_indexed: int
    status: str
