import json

from buffett_rag import answer
from buffett_rag.core import Chunk


def test_persona_prompt_and_citation_guard(monkeypatch):
    monkeypatch.setenv("RAG_LLM_URL", "http://127.0.0.1:11434/v1/chat/completions")
    monkeypatch.setenv("RAG_LLM_MODEL", "local-test-model")
    captured = []

    class FakeResponse:
        def __init__(self, message):
            self.message = message

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def fake_urlopen(request, timeout):
        payload = json.loads(request.data)
        captured.append(payload)
        text = "I discussed return on equity in that letter [1977-0001]."
        return FakeResponse({"choices": [{"message": {"content": text}}]})

    monkeypatch.setattr(answer, "urlopen", fake_urlopen)
    monkeypatch.setattr(answer.json, "load", lambda response: response.message)
    chunk = Chunk("1977-0001", 1977, "https://www.berkshirehathaway.com/letters/1977.html",
                  5, 6, "return on equity capital")
    for question in ("What do you think about ROE?", "What did Buffett think about ROE?"):
        text, warning = answer.generate(question, [chunk])
        assert warning is None and "[1977-0001]" in text
    assert all("first-person" in call["messages"][0]["content"] for call in captured)

    def no_citation(request, timeout):
        return FakeResponse({"choices": [{"message": {"content": "I like ROE."}}]})

    monkeypatch.setattr(answer, "urlopen", no_citation)
    text, warning = answer.generate("What do you think?", [chunk])
    assert text is None and "citations" in warning
