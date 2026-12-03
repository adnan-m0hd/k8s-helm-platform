import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
RUNBOOKS_DIR = Path(os.getenv("RUNBOOKS_DIR", "/app/runbooks"))
LLM_URL = os.getenv("LLM_URL", "http://localhost:11434/api/generate")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:1.5b")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "160"))

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "if", "in", "into", "is", "it", "my", "of",
    "on", "or", "our", "should", "the", "their", "this", "to", "up", "we",
    "what", "when", "where", "which", "who", "why", "with", "you", "your",
}


def tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9\-_]*", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in STOPWORDS]


def load_runbooks(directory: Path) -> List[Dict[str, str]]:
    docs: List[Dict[str, str]] = []
    if not directory.exists():
        return docs

    for path in sorted(directory.glob("*.md")):
        content = path.read_text(encoding="utf-8").strip()
        first_line = content.splitlines()[0].lstrip("# ").strip() if content else path.stem
        docs.append({"id": path.name, "title": first_line, "content": content})
    return docs


def retrieve_top_runbook(question: str, docs: List[Dict[str, str]]) -> Tuple[Dict[str, str] | None, int]:
    q_tokens = set(tokenize(question))
    if not q_tokens or not docs:
        return None, 0

    best_doc = None
    best_score = 0

    for doc in docs:
        title_tokens = set(tokenize(doc["title"]))
        body_tokens = set(tokenize(doc["content"]))
        score = (3 * len(q_tokens & title_tokens)) + len(q_tokens & body_tokens)
        if score > best_score:
            best_score = score
            best_doc = doc

    if best_score == 0:
        return None, 0
    return best_doc, best_score


@app.get("/health")
def health():
    return jsonify({"status": "ok", "version": APP_VERSION}), 200


@app.post("/ask")
def ask():
    payload = request.get_json(silent=True) or {}
    question = str(payload.get("question", "")).strip()

    if not question:
        return jsonify({"error": "Missing required field: question"}), 400

    docs = load_runbooks(RUNBOOKS_DIR)
    matched_doc, score = retrieve_top_runbook(question, docs)

    if matched_doc is None:
        return jsonify({"answer": "No relevant runbook found.", "source": None, "score": 0}), 200

    prompt = (
        "You are an on-call Site Reliability Engineer. Answer the user's incident question "
        "concisely using ONLY the runbook below. Include exact kubectl commands from the runbook.\n\n"
        f"RUNBOOK ({matched_doc['id']}):\n{matched_doc['content']}\n\n"
        f"QUESTION: {question}\n"
        "ANSWER:"
    )

    try:
        resp = requests.post(
            LLM_URL,
            json={
                "model": LLM_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": LLM_MAX_TOKENS},
            },
            timeout=LLM_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        llm_data = resp.json()
        answer_text = str(llm_data.get("response", "")).strip() or "LLM returned an empty response."
    except requests.RequestException as exc:
        return (
            jsonify(
                {
                    "error": "Upstream LLM service unavailable",
                    "detail": str(exc),
                    "source": matched_doc["id"],
                }
            ),
            502,
        )

    return (
        jsonify(
            {
                "answer": answer_text,
                "source": matched_doc["id"],
                "title": matched_doc["title"],
                "score": score,
                "model": LLM_MODEL,
            }
        ),
        200,
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)
