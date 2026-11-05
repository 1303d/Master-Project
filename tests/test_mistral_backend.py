"""The mistral provider: OpenAI-compatible request to api.mistral.ai, JSON mode, its own cache key. No network.

    py -m pytest tests/test_mistral_backend.py -q
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import extract_skills as ex  # noqa: E402


class FakeResponse:
    status_code, headers = 200, {}

    def json(self):
        return {"choices": [{"message": {"content": json.dumps({"skills": [{"skill": "SQL", "evidence": "SQL"}]})}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 7}}


def test_request_shape(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    sent = {}
    monkeypatch.setattr(ex.requests, "post", lambda url, headers, json, timeout: sent.update(url=url, headers=headers,
                                                                                           body=json) or FakeResponse())
    out, t_in, t_out = ex.BACKENDS["mistral"]("mistral-large-test").extract("system prompt", "We need SQL.")
    assert sent["url"] == "https://api.mistral.ai/v1/chat/completions"
    assert sent["headers"]["Authorization"] == "Bearer test-key"
    assert sent["body"]["response_format"] == {"type": "json_object"} and "reasoning_format" not in sent["body"]
    assert sent["body"]["top_p"] == 1  # needed with temperature 0
    assert out["skills"][0]["skill"] == "SQL" and (t_in, t_out) == (12, 7)


def test_cache_key_names_provider():
    m, g = ex.call_settings("mistral", "same-model", typed=True), ex.call_settings("groq", "same-model", typed=True)
    assert m["provider"] == "mistral" and m["top_p"] == 1 and "provider" not in g  # older providers keep their keys
    assert ex.cache_key("same-model", "sha", m, "text") != ex.cache_key("same-model", "sha", g, "text")


def test_reasoning_blocks_skipped(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    answer = [{"type": "thinking", "thinking": [{"type": "text", "text": "The posting asks for SQL."}]},
              {"type": "text", "text": json.dumps({"skills": [{"skill": "SQL", "evidence": "SQL"}]})}]
    resp = FakeResponse()
    resp.json = lambda: {"choices": [{"message": {"content": answer}}], "usage": {"prompt_tokens": 1, "completion_tokens": 2}}
    monkeypatch.setattr(ex.requests, "post", lambda *a, **k: resp)
    out, _, _ = ex.BACKENDS["mistral"]("mistral-large-test").extract("s", "t")
    assert out == {"skills": [{"skill": "SQL", "evidence": "SQL"}]}


def test_repeat_changes_key_only_when_set(monkeypatch):
    base = ex.call_settings("mistral", "m", typed=True)
    monkeypatch.setattr(ex, "REPEAT", 2)
    rep = ex.call_settings("mistral", "m", typed=True)
    assert "repeat" not in base and rep["repeat"] == 2
    assert ex.cache_key("m", "sha", base, "t") != ex.cache_key("m", "sha", rep, "t")
