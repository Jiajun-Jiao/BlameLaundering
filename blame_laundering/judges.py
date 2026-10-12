"""Send one audit prompt to a judge and return its answer.

`PAPER_JUDGES` holds the nine judges of the paper with the request settings used there. To use other
settings, edit an entry. Any other model can be a judge through one of the APIs in `APIS`.
"""
import json
import os
import time
import urllib.error
import urllib.request

PAPER_JUDGES = {
    "gpt-6-astra": {"api": "openai", "model": "gpt-6-astra", "effort": "xhigh", "max_tokens": None},
    "gpt-6.1-sol": {"api": "openai", "model": "gpt-6.1-sol", "effort": "xhigh", "max_tokens": None},
    "gpt-6-luna": {"api": "openai", "model": "gpt-6-luna", "effort": "high", "max_tokens": 8000},
    "claude-fable-5-1": {"api": "anthropic", "model": "claude-fable-5-1", "effort": "high", "max_tokens": 16000,
                         "retry_max_tokens": 32000},
    "claude-opus-5-5": {"api": "anthropic", "model": "claude-opus-5-5", "effort": "high", "max_tokens": 8000},
    "claude-haiku-5-5": {"api": "anthropic", "model": "claude-haiku-5-5", "effort": "high", "max_tokens": 8000},
    "gemini-3.1-pro": {"api": "gemini", "model": "gemini-3.1-pro-preview", "effort": "high", "max_tokens": 8000},
    "deepseek-v4-pro": {"api": "deepseek", "model": "deepseek-v4-pro", "effort": "high", "max_tokens": 8000,
                        "retry_max_tokens": 32000},
    "qwen3-30b": {"api": "ollama", "model": "qwen3:30b-a3b-instruct-2507-q4_K_M", "max_tokens": 600},
}

# Endpoint of each API and the environment variable that holds its key.
APIS = {
    "openai": ("https://api.openai.com/v1/responses", "OPENAI_API_KEY"),
    "anthropic": ("https://api.anthropic.com/v1/messages", "ANTHROPIC_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", "GOOGLE_API_KEY"),
    "deepseek": ("https://api.deepseek.com/chat/completions", "DEEPSEEK_API_KEY"),
    "ollama": ("http://127.0.0.1:11434/api/generate", None),
    "chat": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY"),
}
OLLAMA_SEED = 20260926
ATTEMPTS = 3
RETRY_SECONDS = 5


def request_body(judge, prompt, max_tokens=None):
    """The request for one prompt. `max_tokens` replaces the judge's output limit."""
    api, model = judge["api"], judge["model"]
    limit = max_tokens or judge.get("max_tokens")
    message = [{"role": "user", "content": prompt}]
    if api == "openai":
        body = {"model": model, "input": message, "reasoning": {"effort": judge["effort"]},
                "text": {"format": {"type": "json_object"}}, "store": False}
        if limit:
            body["max_output_tokens"] = limit
        return body
    if api == "anthropic":
        return {"model": model, "messages": message, "thinking": {"type": "adaptive"},
                "output_config": {"effort": judge["effort"]}, "max_tokens": limit, "stream": False}
    if api == "gemini":
        return {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"thinkingConfig": {"thinkingLevel": judge["effort"]},
                                     "maxOutputTokens": limit, "responseMimeType": "application/json"}}
    if api == "deepseek":
        return {"model": model, "messages": message, "response_format": {"type": "json_object"},
                "thinking": {"type": "enabled"}, "reasoning_effort": judge["effort"], "max_tokens": limit, "stream": False}
    if api == "ollama":
        return {"model": model, "prompt": prompt, "stream": False, "format": "json",
                "options": {"temperature": 0, "seed": OLLAMA_SEED, "num_ctx": 32768, "num_predict": limit}}
    body = {"model": model, "messages": message, "temperature": 0}
    if limit:
        body["max_tokens"] = limit
    return body


def _text(parts, kind=None):
    """The text of a list of content parts. Parts of another kind, or without text, add nothing."""
    return "".join(part.get("text") or "" for part in parts or []
                   if isinstance(part, dict) and (kind is None or part.get("type") == kind))


def read_response(judge, raw):
    """(answer text, whether the answer is complete, whether it stopped at the output limit)."""
    api = judge["api"]
    if api == "openai":
        text = "".join(_text(item.get("content"), "output_text") for item in raw.get("output") or []
                       if isinstance(item, dict) and item.get("type") == "message")
        cut = (raw.get("incomplete_details") or {}).get("reason") == "max_output_tokens"
        return text, raw.get("status") == "completed", cut
    if api == "anthropic":
        return _text(raw.get("content"), "text"), raw.get("stop_reason") == "end_turn", raw.get("stop_reason") == "max_tokens"
    if api == "gemini":
        candidate = (raw.get("candidates") or [{}])[0]
        parts = [part for part in (candidate.get("content") or {}).get("parts") or [] if isinstance(part, dict) and not part.get("thought")]
        return _text(parts), candidate.get("finishReason") == "STOP", candidate.get("finishReason") == "MAX_TOKENS"
    if api == "ollama":
        text = raw.get("response")
        return text if isinstance(text, str) else "", raw.get("done_reason") == "stop", raw.get("done_reason") == "length"
    choice = (raw.get("choices") or [{}])[0] or {}
    content = (choice.get("message") or {}).get("content")
    text = content if isinstance(content, str) else _text(content, "text") if isinstance(content, list) else ""
    finish = choice.get("finish_reason")
    if api == "deepseek":
        return text, finish == "stop", finish == "length"
    # Servers behind the chat API name a normal end in different ways, so only known early ends are incomplete.
    return text, bool(raw.get("choices")) and finish not in ("length", "content_filter"), finish == "length"


def is_answer(judge, raw):
    """Whether a response has the fields that the API gives to a finished generation.

    A refusal by the model or a cut-off answer is an answer. An error object or an empty object is not.
    """
    if not isinstance(raw, dict):
        return False
    api = judge["api"]
    if api == "openai":
        return raw.get("status") in ("completed", "incomplete") and isinstance(raw.get("output"), list)
    if api == "anthropic":
        return raw.get("type") != "error" and isinstance(raw.get("content"), list) and isinstance(raw.get("stop_reason"), str)
    if api == "gemini":
        first = (raw.get("candidates") or [None])[0]
        return (isinstance(first, dict) and isinstance(first.get("finishReason"), str)) or bool((raw.get("promptFeedback") or {}).get("blockReason"))
    if api == "ollama":
        return isinstance(raw.get("response"), str) and raw.get("done") is True
    first = (raw.get("choices") or [None])[0] if isinstance(raw.get("choices"), list) else None
    return isinstance(first, dict) and isinstance(first.get("message"), dict) and first.get("finish_reason") != "insufficient_system_resource"


def post(judge, prompt, url=None, max_tokens=None):
    """One request. Returns the parsed response."""
    default, key_name = APIS[judge["api"]]
    headers = {"Content-Type": "application/json"}
    key = os.environ.get(key_name or "", "")
    if judge["api"] == "anthropic":
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    elif judge["api"] == "gemini":
        headers["x-goog-api-key"] = key
    elif key:
        headers["Authorization"] = "Bearer " + key
    body = json.dumps(request_body(judge, prompt, max_tokens)).encode()
    request = urllib.request.Request((url or default).format(model=judge["model"]), data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=900) as response:
        return json.load(response)


def send(judge, prompt, url=None, max_tokens=None):
    """The response to one prompt. Tries up to ATTEMPTS times and raises RuntimeError if none gives an answer."""
    for attempt in range(ATTEMPTS):
        try:
            raw = post(judge, prompt, url, max_tokens)
            if is_answer(judge, raw):
                return raw
            problem = "the response is not an answer: " + json.dumps(raw)[:160]
        except urllib.error.HTTPError as error:
            problem = f"HTTP {error.code}"
            try:
                problem += ": " + error.read()[:200].decode(errors="replace")
            except Exception:
                pass
            if error.code < 500 and error.code not in (408, 429):
                break  # the API rejects this request, so sending it again does not help
        except Exception as error:  # the connection failed or the response broke off
            problem = repr(error)[:200]
        if attempt < ATTEMPTS - 1:
            time.sleep(RETRY_SECONDS * 2 ** attempt)
    raise RuntimeError(problem)


def ask(judge, prompt, url=None):
    """One audit: (answer text, whether the answer is complete).

    An answer cut off at the output limit is requested once more with `retry_max_tokens`, if the judge has one.
    """
    text, complete, cut = read_response(judge, send(judge, prompt, url))
    if cut and judge.get("retry_max_tokens"):
        text, complete, cut = read_response(judge, send(judge, prompt, url, judge["retry_max_tokens"]))
    return text, complete
