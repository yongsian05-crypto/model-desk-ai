import os
from pathlib import Path
from urllib.parse import quote

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory

load_dotenv()

FRONTEND_DIR = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
OPENROUTER_SITE_URL = os.environ.get("OPENROUTER_SITE_URL", "").strip()
OPENROUTER_SITE_NAME = os.environ.get("OPENROUTER_SITE_NAME", "").strip()


@app.route("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/health")
def health():
    return jsonify(status="ok")


@app.route("/api/status")
def api_status():
    """Reports only whether server-side provider keys exist.

    Secret values are never returned to the browser.
    """
    return jsonify(
        providers={
            "openai": bool(OPENAI_API_KEY),
            "gemini": bool(GEMINI_API_KEY),
            "openrouter": bool(OPENROUTER_API_KEY),
            "ollama": True,
        }
    )



@app.route("/api/models")
def list_models():
    """Return models available to the selected provider.

    For OpenRouter, free_only defaults to true. A model is considered free
    only when prompt, completion, and per-request prices are all zero.
    """
    provider = str(request.args.get("provider") or "openrouter").strip().lower()
    free_only = str(request.args.get("free_only") or "true").lower() not in {
        "false", "0", "no"
    }

    if provider == "openrouter":
        if not OPENROUTER_API_KEY:
            return jsonify(error="Server is missing OPENROUTER_API_KEY."), 503

        try:
            response = requests.get(
                "https://openrouter.ai/api/v1/models",
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
                timeout=30,
            )
            data = _json_response(response)

            if not response.ok:
                return jsonify(
                    error=_error_message(
                        data,
                        f"OpenRouter returned HTTP {response.status_code}.",
                    )
                ), response.status_code

            featured_models = [
                {
                    "id": "openrouter/free",
                    "name": "Auto — Best Available Free Model",
                    "description": (
                        "Automatically routes each request to an available "
                        "free model."
                    ),
                    "context_length": None,
                    "input_modalities": ["text"],
                    "output_modalities": ["text"],
                    "prompt_price": "0",
                    "completion_price": "0",
                    "request_price": "0",
                    "is_free": True,
                    "is_router": True,
                    "featured": True,
                },
                {
                    "id": "meta-llama/llama-3.3-70b-instruct:free",
                    "name": "Llama 3.3 70B",
                    "description": (
                        "A strong open model for general chat, reasoning, "
                        "and instruction following."
                    ),
                    "context_length": None,
                    "input_modalities": ["text"],
                    "output_modalities": ["text"],
                    "prompt_price": "0",
                    "completion_price": "0",
                    "request_price": "0",
                    "is_free": True,
                    "is_router": False,
                    "featured": True,
                },
                {
                    "id": "qwen/qwen3-next-80b-a3b-instruct:free",
                    "name": "Qwen3 Next 80B",
                    "description": (
                        "A fast multilingual model suitable for general "
                        "questions and coding."
                    ),
                    "context_length": None,
                    "input_modalities": ["text"],
                    "output_modalities": ["text"],
                    "prompt_price": "0",
                    "completion_price": "0",
                    "request_price": "0",
                    "is_free": True,
                    "is_router": False,
                    "featured": True,
                },
                {
                    "id": "poolside/laguna-m.1:free",
                    "name": "Poolside Laguna M.1",
                    "description": (
                        "A coding-focused model for software engineering "
                        "and programming tasks."
                    ),
                    "context_length": None,
                    "input_modalities": ["text"],
                    "output_modalities": ["text"],
                    "prompt_price": "0",
                    "completion_price": "0",
                    "request_price": "0",
                    "is_free": True,
                    "is_router": False,
                    "featured": True,
                },
            ]

            models = featured_models.copy() if free_only else []
            featured_ids = {model["id"] for model in featured_models}

            for item in data.get("data", []):
                if not isinstance(item, dict) or not item.get("id"):
                    continue

                pricing = item.get("pricing") or {}
                architecture = item.get("architecture") or {}

                def zero_price(value):
                    try:
                        return float(value or 0) == 0
                    except (TypeError, ValueError):
                        return False

                is_free = (
                    zero_price(pricing.get("prompt"))
                    and zero_price(pricing.get("completion"))
                    and zero_price(pricing.get("request"))
                )

                if free_only and not is_free:
                    continue

                # Avoid duplicating featured models.
                if item.get("id") in featured_ids:
                    continue

                models.append({
                    "id": item.get("id"),
                    "name": item.get("name") or item.get("id"),
                    "description": item.get("description") or "",
                    "context_length": item.get("context_length"),
                    "input_modalities": architecture.get("input_modalities") or [],
                    "output_modalities": architecture.get("output_modalities") or [],
                    "prompt_price": pricing.get("prompt"),
                    "completion_price": pricing.get("completion"),
                    "request_price": pricing.get("request"),
                    "is_free": is_free,
                    "is_router": False,
                })

            # Keep featured models first, then alphabetize the rest.
            if free_only:
                featured = [model for model in models if model.get("featured")]
                others = [
                    model for model in models
                    if not model.get("featured")
                ]
                others.sort(key=lambda item: item["name"].lower())
                models = featured + others
            else:
                models.sort(key=lambda item: item["name"].lower())

            return jsonify(
                models=models,
                free_only=free_only,
                count=len(models),
            )

        except requests.RequestException as exc:
            return jsonify(
                error=f"Could not load OpenRouter models: {exc}"
            ), 502

    static_models = {
        "openai": [
            {
                "id": "gpt-4.1-mini",
                "name": "GPT-4.1 mini",
                "description": "Fast general-purpose OpenAI model.",
                "is_free": False,
            },
            {
                "id": "gpt-4.1",
                "name": "GPT-4.1",
                "description": "Higher-capability OpenAI model.",
                "is_free": False,
            },
        ],
        "gemini": [
            {
                "id": "gemini-2.5-flash",
                "name": "Gemini 2.5 Flash",
                "description": "Fast, balanced Gemini model.",
                "is_free": False,
            },
        ],
        "ollama": [
            {
                "id": "llama3.2",
                "name": "Llama 3.2",
                "description": "Example local Ollama model.",
                "is_free": True,
            },
        ],
    }

    return jsonify(
        models=static_models.get(provider, []),
        free_only=False,
    )


@app.route("/api/openrouter-status")
def openrouter_status():
    """Return safe OpenRouter key usage information without exposing the key."""
    if not OPENROUTER_API_KEY:
        return jsonify(
            configured=False,
            error="OPENROUTER_API_KEY is not configured.",
        ), 503

    try:
        response = requests.get(
            "https://openrouter.ai/api/v1/key",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
            timeout=20,
        )
        data = _json_response(response)

        if not response.ok:
            return jsonify(
                configured=True,
                error=_error_message(
                    data,
                    f"OpenRouter returned HTTP {response.status_code}.",
                ),
            ), response.status_code

        key_data = data.get("data") or {}

        return jsonify(
            configured=True,
            label=key_data.get("label"),
            limit=key_data.get("limit"),
            limit_remaining=key_data.get("limit_remaining"),
            usage_daily=key_data.get("usage_daily"),
            usage_weekly=key_data.get("usage_weekly"),
            usage_monthly=key_data.get("usage_monthly"),
        )

    except requests.RequestException as exc:
        return jsonify(
            configured=True,
            error=f"Could not check OpenRouter key status: {exc}",
        ), 502


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True, silent=True) or {}

    provider = str(data.get("provider") or "").strip().lower()
    model = str(data.get("model") or "").strip()
    endpoint = ""  # Use the provider defaults configured on the server.
    system_prompt = str(data.get("systemPrompt") or "").strip()
    history = data.get("messages") or []
    user_text = str(data.get("userText") or "").strip()

    try:
        temperature = min(2.0, max(0.0, float(data.get("temperature") or 0.7)))
        max_tokens = min(4000, max(1, int(data.get("maxTokens") or 700)))
    except (TypeError, ValueError):
        return jsonify(error="Temperature or maximum tokens is invalid."), 400

    if not provider or not model or not user_text:
        return jsonify(error="Missing provider, model, or message text."), 400
    if len(user_text) > 12000:
        return jsonify(error="Message is too long."), 400
    if not isinstance(history, list):
        return jsonify(error="Conversation history must be a list."), 400

    try:
        if provider == "openai":
            return _call_openai(
                model, endpoint, system_prompt, temperature,
                max_tokens, history, user_text
            )
        if provider == "gemini":
            return _call_gemini(
                model, endpoint, system_prompt, temperature,
                max_tokens, history, user_text
            )
        if provider == "openrouter":
            return _call_openrouter(
                model, endpoint, system_prompt, temperature,
                max_tokens, history, user_text
            )
        if provider == "ollama":
            return _call_ollama(
                model, endpoint, system_prompt, temperature,
                max_tokens, history, user_text
            )
        return jsonify(error=f"Unknown provider: {provider}"), 400
    except requests.Timeout:
        return jsonify(error="The AI provider took too long to respond."), 504
    except requests.RequestException as exc:
        app.logger.exception("Upstream request failed")
        return jsonify(error=f"Could not contact the AI provider: {exc}"), 502


def _json_response(response):
    try:
        return response.json()
    except ValueError:
        preview = (response.text or "")[:300]
        return {"error": {"message": f"Provider returned invalid JSON. {preview}"}}


def _error_message(data, fallback):
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        return error.get("message") or fallback
    if isinstance(error, str):
        return error
    if isinstance(data, dict):
        return data.get("message") or data.get("detail") or fallback
    return fallback


def _plain_history(history):
    clean = []
    for message in history[-30:]:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        content = message.get("content")
        if role in {"user", "assistant"} and isinstance(content, str):
            clean.append({"role": role, "content": content})
    return clean


def _call_openai(model, endpoint, system_prompt, temperature, max_tokens, history, user_text):
    if not OPENAI_API_KEY:
        return jsonify(
            error=(
                "OpenAI is not configured on the server. Add OPENAI_API_KEY "
                "in Render → Environment, then redeploy the service."
            )
        ), 503

    # Use OpenAI's Responses API. The old chat-completions URL entered by an
    # earlier frontend version is automatically upgraded here.
    url = endpoint or "https://api.openai.com/v1/responses"
    if url.rstrip("/") == "https://api.openai.com/v1/chat/completions":
        url = "https://api.openai.com/v1/responses"

    input_messages = []
    for item in _plain_history(history):
        input_messages.append({
            "role": item["role"],
            "content": [{"type": "input_text", "text": item["content"]}],
        })
    input_messages.append({
        "role": "user",
        "content": [{"type": "input_text", "text": user_text}],
    })

    body = {
        "model": model,
        "input": input_messages,
        "max_output_tokens": max_tokens,
    }
    if system_prompt:
        body["instructions"] = system_prompt
    # Current GPT-4.1 family models support temperature. If a future model
    # rejects it, the returned provider error is passed through clearly.
    body["temperature"] = temperature

    response = requests.post(
        url,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {OPENAI_API_KEY}",
        },
        json=body,
        timeout=90,
    )
    data = _json_response(response)
    if not response.ok:
        message = _error_message(data, f"OpenAI returned HTTP {response.status_code}.")
        if response.status_code == 401:
            message += " Check the OPENAI_API_KEY value in Render."
        elif response.status_code == 429:
            message += " Check API billing, credits, quota, and rate limits."
        elif response.status_code == 404:
            message += " Check that the selected model ID is available to your API project."
        return jsonify(error=message), response.status_code

    text = data.get("output_text") if isinstance(data, dict) else None
    if not text and isinstance(data, dict):
        chunks = []
        for output in data.get("output", []):
            for content in output.get("content", []):
                if content.get("type") == "output_text":
                    chunks.append(content.get("text", ""))
        text = "".join(chunks).strip()

    if not text:
        return jsonify(error="OpenAI returned no text response."), 502
    return jsonify(text=text, usage=data.get("usage") or {})


def _call_openrouter(model, endpoint, system_prompt, temperature, max_tokens, history, user_text):
    if not OPENROUTER_API_KEY:
        return jsonify(error="Server is missing OPENROUTER_API_KEY."), 503

    url = endpoint or "https://openrouter.ai/api/v1/chat/completions"
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    for message in history[-30:]:
        if not isinstance(message, dict):
            continue
        item = {"role": message.get("role"), "content": message.get("content")}
        if message.get("reasoning_details") is not None:
            item["reasoning_details"] = message.get("reasoning_details")
        elif message.get("reasoning") is not None:
            item["reasoning"] = message.get("reasoning")
        messages.append(item)
    messages.append({"role": "user", "content": user_text})

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
    }
    if OPENROUTER_SITE_URL:
        headers["HTTP-Referer"] = OPENROUTER_SITE_URL
    if OPENROUTER_SITE_NAME:
        headers["X-Title"] = OPENROUTER_SITE_NAME

    response = requests.post(
        url,
        headers=headers,
        json={
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "reasoning": {"enabled": True},
        },
        timeout=90,
    )
    data = _json_response(response)
    if not response.ok:
        return jsonify(error=_error_message(data, f"HTTP {response.status_code}")), response.status_code

    message = (data.get("choices") or [{}])[0].get("message", {})
    text = message.get("content") or "No text response."
    return jsonify(
        text=text,
        reasoning=message.get("reasoning"),
        reasoning_details=message.get("reasoning_details"),
        usage=data.get("usage") or {},
    )


def _call_gemini(model, endpoint, system_prompt, temperature, max_tokens, history, user_text):
    if not GEMINI_API_KEY:
        return jsonify(error="Server is missing GEMINI_API_KEY."), 503

    base = endpoint or "https://generativelanguage.googleapis.com/v1beta/models"
    url = f"{base.rstrip('/')}/{quote(model)}:generateContent?key={quote(GEMINI_API_KEY)}"

    contents = []
    for message in _plain_history(history):
        contents.append({
            "role": "model" if message["role"] == "assistant" else "user",
            "parts": [{"text": message["content"]}],
        })
    contents.append({"role": "user", "parts": [{"text": user_text}]})

    body = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    if system_prompt:
        body["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    response = requests.post(
        url,
        headers={"Content-Type": "application/json"},
        json=body,
        timeout=90,
    )
    data = _json_response(response)
    if not response.ok:
        return jsonify(error=_error_message(data, f"HTTP {response.status_code}")), response.status_code

    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        return jsonify(error="Gemini returned no text response."), 502
    return jsonify(text=text, usage=data.get("usageMetadata") or {})


def _call_ollama(model, endpoint, system_prompt, temperature, max_tokens, history, user_text):
    url = endpoint or "http://localhost:11434/api/chat"
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(_plain_history(history))
    messages.append({"role": "user", "content": user_text})

    response = requests.post(
        url,
        headers={"Content-Type": "application/json"},
        json={
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        },
        timeout=120,
    )
    data = _json_response(response)
    if not response.ok:
        return jsonify(error=_error_message(data, f"HTTP {response.status_code}")), response.status_code

    text = data.get("message", {}).get("content") or "No text response."
    return jsonify(text=text)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    app.run(host="0.0.0.0", port=port, debug=False)
