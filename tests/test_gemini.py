"""Tests of the calls to the LLM with a small fake server."""
import io
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import gemini
from config import UserError

SCHEMA = {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]}


def good(text='{"n": 5}'):
    return 200, {"candidates": [{"content": {"parts": [{"text": text}]}}], "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 100}}


@pytest.fixture(autouse=True)
def use_gemini(monkeypatch):
    """The keys in the .env of this computer must not change the tests."""
    monkeypatch.setattr(gemini, "PROVIDER", "gemini")
    monkeypatch.setattr(gemini, "LLM", "gemini-3.1-flash-lite")


@pytest.fixture
def google(monkeypatch, tmp_path):
    replies, seen = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((self.path, body, self.headers["x-goog-api-key"] or self.headers["Authorization"]))
            code, reply = replies.pop(0)
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps(reply).encode())

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(gemini, "URL", f"http://127.0.0.1:{server.server_port}/models")
    monkeypatch.setattr(gemini, "CACHE", None)
    monkeypatch.setattr(gemini, "_cached", {})
    monkeypatch.setattr(gemini.time, "sleep", lambda s: seen.append(s))
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    yield replies, seen
    server.shutdown()


def test_answer_and_cost(google):
    google[0].append(good())
    before = gemini.usage["dollars"]
    assert gemini.ask("s", "u", SCHEMA) == {"n": 5}
    assert gemini.usage["dollars"] > before
    path, body, key = google[1][0]
    assert "test" not in path and key == "test" and body["generationConfig"]["responseFormat"]["text"]["schema"] == SCHEMA


def test_waits_as_long_as_google_says(google):
    google[0].extend([(429, {"error": {"details": [{"retryDelay": "7s"}]}}), good()])
    assert gemini.ask("s", "u", SCHEMA) == {"n": 5} and 8.0 in google[1]


def test_daily_limit_and_bad_key_stop_at_once(google):
    google[0].append((429, {"error": {"details": [{"violations": [{"quotaId": "RequestsPerDayPerProject"}]}]}}))
    with pytest.raises(UserError, match="today"):
        gemini.ask("s", "u", SCHEMA)
    google[0].append((400, {"error": {"details": [{"reason": "API_KEY_INVALID"}]}}))
    with pytest.raises(UserError, match="refused the key"):
        gemini.ask("s", "u", SCHEMA)


def test_no_reply_is_asked_again_soon(monkeypatch):
    """A real case: one call never got a reply and the user waited 92 seconds."""
    waits = []

    def urlopen(request, timeout):
        waits.append(timeout)
        if len(waits) < 3:
            raise TimeoutError
        return io.BytesIO(json.dumps(good()[1]).encode())

    monkeypatch.setattr(gemini, "urlopen", urlopen)
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    assert gemini.ask("s", "u", SCHEMA) == {"n": 5} and waits == [12, 24, 36]


def test_missing_key(google, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "PUT_YOUR_KEY_HERE")
    with pytest.raises(UserError, match=".env"):
        gemini.ask("s", "u", SCHEMA)


def test_older_setting_name(google):
    google[0].extend([(400, {"error": "Unknown name responseFormat"}), good()])
    assert gemini.ask("s", "u", SCHEMA) == {"n": 5}
    assert google[1][1][1]["generationConfig"]["responseJsonSchema"] == SCHEMA


def test_cut_answer_is_asked_again(google):
    google[0].extend([good('{"n": '), good()])
    assert gemini.ask("s", "u", SCHEMA, 100) == {"n": 5}
    assert google[1][1][1]["generationConfig"]["maxOutputTokens"] == 200


def test_saved_answers_are_not_paid_twice(google, monkeypatch, tmp_path):
    monkeypatch.setattr(gemini, "CACHE", tmp_path / "c.jsonl")
    google[0].append(good())
    assert gemini.ask("s", "u", SCHEMA) == gemini.ask("s", "u", SCHEMA)
    assert len(google[1]) == 1


@pytest.fixture
def opencode(google, monkeypatch):
    monkeypatch.setattr(gemini, "PROVIDER", "opencode")
    monkeypatch.setattr(gemini, "LLM", "deepseek-v4.1-flash")
    monkeypatch.setattr(gemini, "OPENCODE_URL", gemini.URL)
    monkeypatch.setitem(gemini.PRICES, "deepseek-v4.1-flash", (0.12, 0.48))
    monkeypatch.setenv("OPENCODE_API_KEY", "oc")
    return google


def deepseek(text):
    return 200, {"choices": [{"message": {"content": text}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}


def test_opencode_answer_cost_and_retry(opencode):
    opencode[0].extend([deepseek('{"n": '), deepseek('{"n": 5}')])
    before = gemini.usage["dollars"]
    assert gemini.ask("s", "u", SCHEMA, 100) == {"n": 5}
    assert gemini.usage["dollars"] - before == pytest.approx((2000 * 0.12 + 200 * 0.48) / 1e6)
    (_, first, key), (_, second, _) = opencode[1]
    assert key == "Bearer oc" and first["response_format"]["json_schema"]["schema"] == SCHEMA
    assert [first["max_tokens"], second["max_tokens"]] == [100, 200]


def test_opencode_free_limit_stops_at_once(opencode):
    opencode[0].append((429, {"error": {"type": "FreeUsageLimitError"}}))
    with pytest.raises(UserError, match="free OpenCode limit"):
        gemini.ask("s", "u", SCHEMA)
    assert len(opencode[1]) == 1
