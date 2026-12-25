"""後端 API，使用假的檢索器與語言模型，不需要 Ollama。"""

import json
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.prompts import PromptTemplate

import main_v4


class FakeLLM:
    def invoke(self, prompt):
        self.prompt = prompt
        return "治療肺炎。 請遵照獸醫師指示。"


@pytest.fixture
def llm(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    chain = SimpleNamespace(
        retriever=SimpleNamespace(
            invoke=lambda question: [Document(page_content="甲藥的適應症", metadata={"source": "a.txt"})]
        ),
        llm=FakeLLM(),
        prompt=PromptTemplate.from_template("自訂 {context} / {question}"),
    )
    monkeypatch.setattr(main_v4, "rag_chain", chain)
    return chain.llm


@pytest.fixture
def client(llm):
    return TestClient(main_v4.app)


def test_query_uses_the_configured_prompt(client, llm):
    body = client.post("/api/query", json={"question": "甲藥？", "return_full_prompt": True}).json()
    assert body["sources"] == [{"content": "甲藥的適應症", "file": "a.txt"}]
    assert body["full_prompt"] == llm.prompt == "自訂 甲藥的適應症 / 甲藥？"


def test_streamed_answers_are_saved(client):
    url = f"/api/chats/{client.post('/api/chats', json={}).json()['id']}/messages"
    lines = client.post(url, json={"content": "甲藥？", "stream": True}).text.splitlines()
    events = [json.loads(line) for line in lines]
    assert events[-1] == {"type": "done"}
    streamed = "".join(event["content"] for event in events if event["type"] == "content")

    saved = client.get(url).json()
    assert [message["role"] for message in saved] == ["user", "assistant"]
    assert saved[1]["content"] == streamed
    assert saved[1]["sources"][0]["file"] == "a.txt"


@pytest.mark.parametrize("name", ["../../evil", "/tmp/evil", "..\\evil", "evil.mp3"])
def test_voice_samples_stay_in_their_folder(client, tmp_path, name):
    response = client.post("/api/voice/upload", files={"file": ("a.wav", b"RIFF")}, data={"name": name})
    assert response.json()["voice_id"] == "evil.wav"
    assert [p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()] == [
        "voice_samples/evil.wav"
    ]


def test_voice_names_with_dots_do_not_collide(client):
    def upload(name):
        files = {"file": ("a.wav", b"RIFF")}
        return client.post("/api/voice/upload", files=files, data={"name": name}).json()["voice_id"]

    assert [upload("Dr. Lin"), upload("Dr. Wang.wav")] == ["Dr. Lin.wav", "Dr. Wang.wav"]
    assert upload("Dr. Lin") != "Dr. Lin.wav"


def test_the_page_is_served_here_and_other_sites_get_no_access():
    response = TestClient(main_v4.app).get("/app", headers={"Origin": "https://example.com"})
    assert response.status_code == 200 and "<html" in response.text
    assert "access-control-allow-origin" not in response.headers


def test_a_failed_reranker_is_reported(client, monkeypatch):
    monkeypatch.setitem(sys.modules, "reranker", None)
    body = client.post("/api/query", json={"question": "甲藥？", "enable_reranker": True}).json()
    assert body["stats"]["reranker_enabled"] is False
