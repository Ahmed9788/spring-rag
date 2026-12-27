"""All the calls to the LLM are in this file: Google Gemini, or DeepSeek through OpenCode (PROVIDER in config.py).
python src/gemini.py   tests the key."""
import hashlib
import json
import os
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from config import LLM, OPENCODE_GO, PRICES, PROVIDER, UserError

URL = os.environ.get("GEMINI_URL", "https://generativelanguage.googleapis.com/v1beta/models")
OPENCODE_URL = f"https://opencode.ai/inference/{'go/' if OPENCODE_GO else ''}openai/v1/chat/completions"
SESSION = str(uuid.uuid4())           # Go asks for a stable session id
usage = {"calls": 0, "input": 0, "output": 0, "dollars": 0.0}
FIRST_WAIT = 12         # seconds
CACHE = None            # the evaluation sets a file here, so it can stop and continue without paying twice
_cached = {}


def post(model, action, body, tries=6):
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key or key == "PUT_YOUR_KEY_HERE":
        raise UserError("There is no Gemini key. Open the file .env and write it after GEMINI_API_KEY= "
                        "(on Streamlit Cloud: in Secrets).")
    return send(Request(f"{URL}/{model}:{action}", json.dumps(body).encode(),
                        {"Content-Type": "application/json", "x-goog-api-key": key}), "Gemini", tries)


def post_opencode(body):
    key = os.environ.get("OPENCODE_API_KEY", "")
    if not key:
        raise UserError("There is no OpenCode key. Open the file .env and write it after OPENCODE_API_KEY= "
                        "(on Streamlit Cloud: in Secrets).")
    return send(Request(OPENCODE_URL, json.dumps(body).encode(),
                        {"Content-Type": "application/json", "User-Agent": "rag-client/1.0",
                         "x-opencode-session": SESSION, "Authorization": f"Bearer {key}"}), "OpenCode")


def send(request, name, tries=6):
    for n in range(tries):
        try:
            # a normal answer takes 1 to 5 seconds. Sometimes Google never replies, so ask again soon
            return json.load(urlopen(request, timeout=min(FIRST_WAIT * (n + 1), 60)))
        except HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            if e.code == 429 and "PerDay" in text:
                raise UserError("The free Gemini limit for today is finished. Try again tomorrow, or turn on billing.") from None
            if e.code == 429 and "FreeUsageLimit" in text:
                raise UserError("The free OpenCode limit is finished. Try again later, or write "
                                "OPENCODE_MODEL=deepseek-v4.1-flash in .env to use your paid balance.") from None
            if e.code in (401, 403) or "API_KEY_INVALID" in text:
                raise UserError(f"{name} refused the key. Check the key in the file .env. ({e.code}: {text[:200]})") from None
            if e.code not in (429, 500, 502, 503, 504) or n == tries - 1:
                raise UserError(f"{name} error {e.code}: {text[:400]}") from None
            time.sleep(wait_time(text) if e.code == 429 else 2 ** n)
        except (URLError, TimeoutError, ConnectionError):
            if n == tries - 1:
                raise UserError(f"Cannot reach {name}. Check the internet connection.") from None
            time.sleep(2 ** n)


def wait_time(text):
    """Google says how long to wait: "retryDelay": "23s" """
    try:
        for d in json.loads(text)["error"]["details"]:
            if "retryDelay" in d:
                return min(float(d["retryDelay"].rstrip("s")) + 1, 65)
    except (ValueError, KeyError, TypeError):
        pass
    return 20


def count(model, tokens_in, tokens_out):
    price = PRICES.get(model, (0, 0))
    usage["calls"] += 1
    usage["input"] += tokens_in
    usage["output"] += tokens_out
    usage["dollars"] += (tokens_in * price[0] + tokens_out * price[1]) / 1e6


def ask_gemini(system, user, schema, max_tokens):
    """Returns the text of the answer, the input tokens and the output tokens."""
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": max_tokens,
                                 "responseFormat": {"text": {"mimeType": "application/json", "schema": schema}}}}
    try:
        r = post(LLM, "generateContent", body)
    except UserError as e:
        # the older name of the same setting, in case this model does not know the new one
        if "error 400" not in str(e):
            raise
        del body["generationConfig"]["responseFormat"]
        body["generationConfig"].update(responseMimeType="application/json", responseJsonSchema=schema)
        r = post(LLM, "generateContent", body)
    u = r.get("usageMetadata", {})
    try:
        text = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"] if not p.get("thought"))
    except (KeyError, IndexError, TypeError):
        text = ""
    return text, u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)


def ask_opencode(system, user, schema, max_tokens):
    """The same for DeepSeek. Thinking is off: our questions are small, and it would use up max_tokens."""
    r = post_opencode({"model": LLM, "temperature": 0, "max_tokens": max_tokens, "thinking": {"type": "disabled"},
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                       "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}})
    u = r.get("usage") or {}
    try:
        text = r["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        text = ""
    return text, u.get("prompt_tokens", 0), u.get("completion_tokens", 0)


def ask(system, user, schema, max_tokens=1500):
    """One question to the LLM. The answer is always JSON in the form of `schema`."""
    name = hashlib.sha256(json.dumps([LLM, system, user, schema]).encode()).hexdigest()
    if CACHE and not _cached and CACHE.exists():
        for line in open(CACHE, encoding="utf-8"):
            r = json.loads(line)
            _cached[r["name"]] = r
    if CACHE and name in _cached:
        r = _cached[name]
        count(LLM, r["in"], r["out"])
        return r["answer"]

    t = time.perf_counter()
    provider = ask_opencode if PROVIDER == "opencode" else ask_gemini
    tokens_in = tokens_out = 0
    for limit in (max_tokens, 2 * max_tokens):          # an unusable answer was probably cut
        text, new_in, new_out = provider(system, user, schema, limit)
        tokens_in, tokens_out = tokens_in + new_in, tokens_out + new_out
        try:
            answer = json.loads(text)
            if all(k in answer for k in schema["required"]):
                break
        except (ValueError, TypeError):
            pass
    else:
        count(LLM, tokens_in, tokens_out)
        raise UserError("The LLM did not give a usable answer. Please ask again.")
    count(LLM, tokens_in, tokens_out)
    if CACHE:
        r = {"name": name, "answer": answer, "in": tokens_in, "out": tokens_out, "seconds": round(time.perf_counter() - t, 2)}
        _cached[name] = r
        with open(CACHE, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return answer


if __name__ == "__main__":
    import sys
    try:
        r = ask("Answer in JSON.", "What is 2 + 3?", {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]})
        print(f"{LLM}: OK, 2 + 3 = {r['n']}")
    except UserError as e:
        print("FAILED:", e)
        sys.exit(1)
