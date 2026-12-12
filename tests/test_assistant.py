"""Help assistant: off without a key, two versions (office / field), limits, streaming (with a fake AI service)."""
import os
import tempfile
import warnings

import pytest

os.environ.setdefault("HASSAD_JWT_SECRET", "test-secret-" + "x" * 32)
warnings.filterwarnings("ignore")

from fastapi.testclient import TestClient  # noqa: E402

from api import db as dbm  # noqa: E402
from api.main import app  # noqa: E402
from api.routers import assistant  # noqa: E402
from api.seed import seed  # noqa: E402


@pytest.fixture(scope="module")
def client():
    dbm.init_db(f"sqlite:///{tempfile.mkdtemp()}/test.db")
    seed()
    with TestClient(app) as c:
        yield c


def login(c, phone):
    return {"Authorization": "Bearer " + c.post("/api/auth/login", json={"phone": phone, "password": "demo1234"}).json()["token"]}


ASK = {"messages": [{"role": "user", "content": "How do I request a harvest?"}], "screen": "My fields", "lang": "fr"}


def test_off_without_key(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    h = login(client, "+213000000002")
    assert client.get("/api/assistant/status", headers=h).json() == {"enabled": False, "provider": None, "version": "field", "limit_per_hour": 20}
    r = client.post("/api/assistant/chat", headers=h, json=ASK)
    assert r.status_code == 503 and r.json()["error"]["code"] == "ASSISTANT_OFF"
    assert client.post("/api/assistant/chat", json=ASK).status_code == 401


def test_two_versions_and_streaming(client, monkeypatch):
    seen = {}

    def fake(key, model, system, msgs):
        seen.update(system=system, msgs=msgs, model=model)
        yield "Ouvrez "
        yield "Mes champs."
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(assistant, "_stream_anthropic", fake)
    assistant._calls.clear()

    farmer, office = login(client, "+213000000002"), login(client, "+213000000001")
    r = client.post("/api/assistant/chat", headers=farmer, json=ASK)
    assert r.status_code == 200 and r.text == "Ouvrez Mes champs."
    assert "field assistant" in seen["system"] and "French" in seen["system"] and "My fields" in seen["system"]
    assert "Only answer questions about using this website" in seen["system"] and seen["model"] == "claude-haiku-5-5"

    assert client.get("/api/assistant/status", headers=office).json()["version"] == "office"
    long = {"messages": [{"role": "assistant", "content": "hi"}] + [{"role": "user", "content": "x" * 900}] * 9}
    client.post("/api/assistant/chat", headers=office, json=long)
    assert "office assistant" in seen["system"]
    assert len(seen["msgs"]) <= assistant.MAX_TURNS and seen["msgs"][0]["role"] == "user"
    assert all(len(m["content"]) <= assistant.MAX_CHARS for m in seen["msgs"])


def test_rate_limit(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(assistant, "_stream_anthropic", lambda *a: iter(["ok"]))
    assistant._calls.clear()
    h = login(client, "+213000000002")
    codes = [client.post("/api/assistant/chat", headers=h, json=ASK).status_code for _ in range(assistant.PER_HOUR + 1)]
    assert codes[:-1] == [200] * assistant.PER_HOUR and codes[-1] == 429
