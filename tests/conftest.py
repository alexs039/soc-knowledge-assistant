import os

# Offline, deterministic config for tests (no API key, no model download, no Qdrant server)
os.environ.update(
    {
        "LLM_PROVIDER": "fake",
        "EMBEDDING_PROVIDER": "hash",
        "QDRANT_URL": ":memory:",
        "API_KEY": "test-key",
    }
)

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage


class ScriptedLLM:
    """Fake LLM that answers according to the step of the graph calling it."""

    def __init__(self, relevant: str = "1", answer: str = "Block the IP with ufw [1]."):
        self.relevant = relevant
        self.answer = answer
        self.calls: list[str] = []

    def invoke(self, messages):
        prompt = messages[-1].content
        if "useful excerpts" in prompt:
            self.calls.append("grade")
            return AIMessage(self.relevant)
        if "Rewrite this question" in prompt:
            self.calls.append("rewrite")
            return AIMessage("rewritten question")
        self.calls.append("generate")
        return AIMessage(self.answer)


@pytest.fixture
def llm():
    return ScriptedLLM()


@pytest.fixture
def client(llm):
    from app.main import app

    app.state.llm = llm
    with TestClient(app) as c:
        c.headers["X-API-Key"] = "test-key"
        yield c
