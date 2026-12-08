from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from ollama import chat
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).parent
KB_DIR = BASE_DIR / "kb"
QUESTIONS_FILE = BASE_DIR / "questions.json"
OUTPUT_FILE = BASE_DIR / "audit_log.json"

MODEL_NAME = "llama3.2:3b"
ALWAYS_HUMAN_CATEGORIES = {"incident_history", "contractual_sla", "certifications"}

SYSTEM_PROMPT = """You are a GRC compliance assistant drafting security questionnaire answers strictly from provided Knowledge Base (KB) documents.

Rules:
1. Only state facts directly supported by the provided KB passages. Do not infer, extrapolate, or guess.
2. If the KB does not explicitly and completely support an answer—or if the question asks about incident history, contractual commitments/SLAs, legal terms, or third-party certifications not proven in the KB—set status to "needs_human" and set answer to null.
3. When status is "answered", include exact verbatim quotes from the KB in `citations` along with the `source_file`.
4. Provide a clear `human_review_reason` whenever status is "needs_human".
"""


class Citation(BaseModel):
    source_file: str
    quote: str


class QuestionnaireResponse(BaseModel):
    question_id: str
    status: Literal["answered", "needs_human"]
    answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    human_review_reason: str | None = None


def load_kb(kb_dir: Path) -> str:
    sections: list[str] = []
    for path in sorted(kb_dir.glob("*.md")):
        content = path.read_text(encoding="utf-8").strip()
        sections.append(f"=== SOURCE: kb/{path.name} ===\n{content}")
    return "\n\n".join(sections)


def evaluate_question(kb_text: str, item: dict) -> dict:
    user_prompt = (
        f"Knowledge Base:\n{kb_text}\n\n"
        f"Question ID: {item['id']}\n"
        f"Category: {item.get('category', 'general')}\n"
        f"Question: {item['question']}\n"
    )

    response = chat(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        format=QuestionnaireResponse.model_json_schema(),
        options={"temperature": 0},
    )

    parsed = QuestionnaireResponse.model_validate_json(response.message.content) # type: ignore

    # Deterministic policy backstop: never auto-answer high-risk categories or ungrounded outputs
    category = item.get("category", "")
    if category in ALWAYS_HUMAN_CATEGORIES and parsed.status == "answered":
        parsed.status = "needs_human"
        parsed.answer = None
        parsed.human_review_reason = (
            f"Category '{category}' requires mandatory human review."
        )
    elif parsed.status == "answered" and not parsed.citations:
        parsed.status = "needs_human"
        parsed.answer = None
        parsed.human_review_reason = (
            "No supporting KB citations were provided; escalated to human."
        )

    return {
        "question_id": item["id"],
        "category": category,
        "question": item["question"],
        "status": parsed.status,
        "answer": parsed.answer,
        "citations": [c.model_dump() for c in parsed.citations],
        "human_review_reason": parsed.human_review_reason,
    }


def main() -> None:
    kb_text = load_kb(KB_DIR)
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))

    kb_hash = hashlib.sha256(kb_text.encode("utf-8")).hexdigest()[:12]
    prompt_hash = hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:12]

    results = [evaluate_question(kb_text, q) for q in questions]

    answered_count = sum(1 for r in results if r["status"] == "answered")
    human_count = sum(1 for r in results if r["status"] == "needs_human")

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": MODEL_NAME,
        "kb_sha256_12": kb_hash,
        "system_prompt_sha256_12": prompt_hash,
        "summary": {
            "total": len(results),
            "answered": answered_count,
            "needs_human": human_count,
        },
        "results": results,
    }

    OUTPUT_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload["summary"], indent=2))
    print(f"Wrote evidence log to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()