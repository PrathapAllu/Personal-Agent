"""API layer tests (FastAPI endpoints) with the agent mocked out.

These tests verify the HTTP/SSE contract between the ChatDoc client and
this backend WITHOUT calling the real LLM. The agent functions imported
into app.api are replaced with fakes via monkeypatch.
"""
import json
import os

os.environ.setdefault("KILO_API_KEY", "test-key-not-real")

import pytest
from fastapi.testclient import TestClient

import app.api as api_module
from app.api import app

client = TestClient(app)


async def _fake_stream(question: str, thread_id: str = "default", processed_input=None):
    for token in ("Hello ", "streamed ", "world"):
        yield token


async def _failing_stream(question: str, thread_id: str = "default", processed_input=None):
    raise RuntimeError("model unavailable")
    yield  # pragma: no cover - makes this an async generator


def _parse_sse(text: str) -> list[dict]:
    events = []
    for line in text.splitlines():
        if line.startswith("data:"):
            events.append(json.loads(line[len("data:") :].strip()))
    return events


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_chat_returns_answer(monkeypatch):
    monkeypatch.setattr(
        api_module,
        "run_agent",
        lambda q, thread_id, processed_input=None: f"answer to: {q}",
    )
    resp = client.post("/api/chat", json={"question": "pending?", "thread_id": "t1"})
    assert resp.status_code == 200
    assert resp.json() == {"answer": "answer to: pending?", "thread_id": "t1"}


def test_chat_agent_failure_is_502(monkeypatch):
    monkeypatch.setattr(
        api_module,
        "run_agent",
        lambda q, thread_id, processed_input=None: "Agent error: boom",
    )
    resp = client.post("/api/chat", json={"question": "x", "thread_id": "t1"})
    assert resp.status_code == 502


def test_chat_validation_rejects_empty_question():
    resp = client.post("/api/chat", json={"question": "", "thread_id": "t1"})
    assert resp.status_code == 422


def test_chat_stream_tokens(monkeypatch):
    monkeypatch.setattr(api_module, "run_agent_stream", _fake_stream)
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"question": "hi", "thread_id": "t-42"},
    ) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        body = "".join(resp.iter_text())

    events = _parse_sse(body)
    assert events[0] == {"type": "meta", "threadId": "t-42"}
    tokens = [e["text"] for e in events if e["type"] == "token"]
    assert "".join(tokens) == "Hello streamed world"
    assert events[-1] == {"type": "done", "threadId": "t-42"}


def test_chat_stream_error_event(monkeypatch):
    monkeypatch.setattr(api_module, "run_agent_stream", _failing_stream)
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"question": "hi", "thread_id": "t-9"},
    ) as resp:
        assert resp.status_code == 200  # stream already started; error is an event
        body = "".join(resp.iter_text())

    events = _parse_sse(body)
    assert events[-1]["type"] == "error"
    assert "model unavailable" in events[-1]["message"]

def test_upload_txt_indexes_document(monkeypatch, tmp_path):
    monkeypatch.setattr(api_module, "DOCS_DIR", tmp_path)
    monkeypatch.setattr(api_module, "index_docs", lambda: 3)

    response = client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )

    assert response.status_code == 200
    assert response.json() == {
        "filename": "notes.txt",
        "chunks_indexed": 3,
        "status": "indexed",
    }
    assert (tmp_path / "notes.txt").exists()


def test_upload_rejects_exe(monkeypatch, tmp_path):
    monkeypatch.setattr(api_module, "DOCS_DIR", tmp_path)

    response = client.post(
        "/api/upload",
        files={"file": ("evil.exe", b"MZ...", "application/octet-stream")},
    )

    assert response.status_code == 400
    assert not (tmp_path / "evil.exe").exists()