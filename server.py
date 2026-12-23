import base64
import io
import json
import os
import time
import zipfile
from pathlib import Path
import requests
from defusedxml import ElementTree
from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_from_directory
from pypdf import PdfReader

load_dotenv()
app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
BASE = "https://openrouter.ai/api/v1"
ROOT = Path(__file__).resolve().parent
catalog = []
expires = 0


def key(mode):
    return (os.getenv("OPENROUTER_" + mode.upper() + "_KEY", "").strip()
            or os.getenv("OPENROUTER_API_KEY", "").strip())


@app.get("/")
def home():
    return send_from_directory(ROOT, "index.html")


@app.get("/health")
def health():
    return jsonify(ok=True)


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="Prepared uploads exceed 16 MB. Try fewer files."), 413


def models():
    global catalog, expires
    if time.monotonic() >= expires:
        try:
            response = requests.get(BASE + "/models", timeout=10)
            response.raise_for_status()
            items = []
            for m in response.json()["data"]:
                pricing = m.get("pricing") or {}
                inputs = (m.get("architecture") or {}).get("input_modalities") or []
                if m["id"] == "openrouter/free" or "text" not in inputs:
                    continue
                if "text" not in ((m.get("architecture") or {}).get("output_modalities") or ["text"]):
                    continue
                if not m["id"].endswith(":free") and not (
                    str(pricing.get("prompt")) == "0" and str(pricing.get("completion")) == "0"
                    and all(str(pricing.get(k, "0")) == "0" for k in ("request", "image"))):
                    continue
                items.append(dict(id=m["id"], name=m.get("name") or m["id"], vision="image" in inputs))
            catalog = sorted(items, key=lambda x: x["name"].lower())
            expires = time.monotonic() + 600
        except (requests.RequestException, KeyError, TypeError, ValueError):
            expires = time.monotonic() + 30
    return [dict(id="openrouter/free", name="Auto · Free", vision=True)] + catalog


@app.get("/api/models")
def options():
    return jsonify(models=models(), chat=bool(key("chat")), vision=bool(key("vision")))


def document(file):
    raw = file.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError("Documents must be under 5 MB each.")
    ext = Path(file.filename or "").suffix.lower()
    try:
        if ext == ".pdf":
            pdf = PdfReader(io.BytesIO(raw))
            if pdf.is_encrypted or len(pdf.pages) > 30:
                raise ValueError()
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        elif ext == ".docx":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if z.getinfo("word/document.xml").file_size > 4_000_000:
                    raise ValueError()
                xml = ElementTree.fromstring(z.read("word/document.xml"))
                text = "\n".join("".join(p.itertext()) for p in xml.iter() if p.tag.endswith("}p"))
        elif ext in ".txt .md .csv .json .py .js .html .css .ts .yaml .yml .log .xml".split():
            text = raw.decode("utf-8-sig")
        else:
            raise ValueError()
    except Exception:
        raise ValueError("Use UTF-8 text, DOCX or an unlocked text PDF of up to 30 pages.") from None
    if not text.strip() or "\x00" in text:
        raise ValueError("No readable text. For scans, attach page images.")
    return "\n\nDocument: " + file.filename[:120] + "\n" + text


@app.post("/api/chat")
def chat():
    pictures = request.files.getlist("images")
    docs = request.files.getlist("documents")
    mode = "vision" if pictures else "chat"
    token = key(mode)
    if not token:
        return jsonify(error=f"Configure the {mode} key in Render first."), 503
    if len(pictures) > 12 or len(docs) > 4:
        return jsonify(error="Too many attachments."), 400
    model = request.form.get("model", "openrouter/free")
    if not any(m["id"] == model and (not pictures or m["vision"]) for m in models()):
        return jsonify(error="Choose an available free model for this attachment."), 400
    try:
        history = json.loads(request.form.get("history", "[]"))
        if not isinstance(history, list):
            raise ValueError()
        messages = [{"role": m["role"], "content": m["content"][:12000]}
                    for m in history[-20:] if isinstance(m, dict)
                    and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
    except ValueError:
        return jsonify(error="Invalid history. Start a new chat."), 400
    instruction = request.form.get("instruction", "")[:2000].strip()
    if instruction:
        messages.insert(0, {"role": "system", "content": instruction})
    text = request.form.get("prompt", "").strip()
    if not text and not pictures and not docs:
        return jsonify(error="Write a message or add a file."), 400
    text = text or "Describe and summarize the attachments."
    try:
        text += "".join(document(f) for f in docs)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    if len(text) > 60000:
        return jsonify(error="Limit the message and extracted text to 60,000 characters."), 400
    parts = [{"type": "text", "text": text}]
    for photo in pictures:
        data = photo.read()
        if not data.startswith(b"\xff\xd8\xff") or len(data) > 3_000_000:
            return jsonify(error="Could not process image. Try a smaller picture."), 400
        parts.append({"type": "text", "text": (photo.filename or "Image")[:160]})
        parts.append({"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")}})
    messages.append({"role": "user", "content": parts if pictures else text})
    try:
        res = requests.post(BASE + "/chat/completions", timeout=100,
                            headers={"Authorization": "Bearer " + token},
                            json={"model": model, "messages": messages, "max_tokens": 2400})
        if not res.ok:
            error = {401: "Check the selected API key in Render.",
                     429: "Rate limit reached. Try later or switch models.",
                     402: "Provider quota unavailable. Check the account limits."}
            return jsonify(error=error.get(res.status_code, "Model unavailable or input unsupported. Try another model or fewer files.")), 502
        data = res.json()
        answer = data["choices"][0]["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError()
        return jsonify(text=answer, model=data.get("model") or model)
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
        return jsonify(error="No response from the model. Please retry."), 502
