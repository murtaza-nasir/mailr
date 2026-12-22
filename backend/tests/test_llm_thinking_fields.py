"""A request for no thinking reaches OpenRouter in OpenRouter's own form (intel/llm.py
_thinking_fields): OpenRouter does not accept chat_template_kwargs, and a Qwen model there thinks
at "high" effort without a reasoning object, its thinking counted against max_tokens."""
import httpx

from mailr.intel import llm


def _body(**extra):
    return {"model": "m", "messages": [], **extra}


def test_openrouter_gets_reasoning_effort_none():
    b = _body(chat_template_kwargs={"enable_thinking": False})
    llm._thinking_fields(b, "https://openrouter.ai/api/v1")
    assert b["reasoning"] == {"effort": "none"}
    assert b["chat_template_kwargs"] == {"enable_thinking": False}


def test_local_and_other_hosted_endpoints_are_left_alone():
    for url in ("http://gpu:5001/v1", "https://api.deepseek.com/v1", "https://openrouter.ai.example/v1"):
        b = _body(chat_template_kwargs={"enable_thinking": False})
        llm._thinking_fields(b, url)
        assert "reasoning" not in b, url


def test_thinking_left_on_and_an_explicit_reasoning_object_are_kept():
    b = _body()
    llm._thinking_fields(b, "https://openrouter.ai/api/v1")
    assert "reasoning" not in b
    b = _body(chat_template_kwargs={"enable_thinking": False}, reasoning={"effort": "low"})
    llm._thinking_fields(b, "https://openrouter.ai/api/v1")
    assert b["reasoning"] == {"effort": "low"}


async def test_chat_sends_the_reasoning_object_to_openrouter(monkeypatch):
    sent: list[dict] = []

    class Ep:
        id = 1
        name = "or"
        base_url = "https://openrouter.ai/api/v1"

    async def resolve(*_a, **_k):
        return llm.Resolved(Ep(), "qwen/qwen4-35b-a3b", None)

    def handler(req: httpx.Request) -> httpx.Response:
        import json
        sent.append(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "ok"},
                                                      "finish_reason": "stop"}]})

    monkeypatch.setattr(llm, "resolve", resolve)
    monkeypatch.setattr(llm, "_http", lambda r, task, **kw: httpx.AsyncClient(transport=httpx.MockTransport(handler),
                                                                               timeout=kw.get("timeout")))
    from mailr.intel import modelcaps, modelhealth
    monkeypatch.setattr(modelcaps, "for_model", lambda m, *_a: m)

    async def record(*_a, **_k):
        return None

    monkeypatch.setattr(modelhealth, "record", record)
    msg = await llm.chat(None, None, [{"role": "user", "content": "hi"}], sensitive=False,  # type: ignore[arg-type]
                         extra={"chat_template_kwargs": {"enable_thinking": False}})
    assert msg["content"] == "ok"
    assert sent[0]["reasoning"] == {"effort": "none"}
