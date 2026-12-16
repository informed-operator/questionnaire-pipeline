from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from ollama import chat
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).parent
KB_DIR = BASE_DIR / "kb"
QUESTIONS_FILE = BASE_DIR / "questions.json"
OUTPUT_FILE = BASE_DIR / "audit_log.json"
SYSTEM_PROMPT_FILE = BASE_DIR / "system_prompt.txt"

MODEL_NAME = "llama3.2:3b"
ALWAYS_HUMAN_CATEGORIES = {"incident_history", "contractual_sla", "certifications"}
HIGH_RISK_PATTERNS = (
    r"\b(breach|incident|compromise)\b",
    r"\b(sla|uptime\s+guarantee|service\s+credit|indemnif)\b",
    r"\b(soc\s*2|iso\s*42001|iso\s*27001\s+certif|fedramp|attestation)\b",
)


class Citation(BaseModel):
    source_file: str
    quote: str


class QuestionnaireResponse(BaseModel):
    question_id: str
    status: Literal["answered", "needs_human"]
    answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    human_review_reason: str | None = None

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run local compliance questionnaire evaluation against the KB."
    )
    parser.add_argument(
        "--attempt-all",
        action="store_true",
        default=False,
        help=(
            "Send high-risk questions to the LLM instead of short-circuiting "
            "before inference (useful for capturing raw hallucination attempts in audit_log.json)."
        ),
    )
    return parser.parse_args()

def load_kb_files(kb_dir: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(kb_dir.glob("*.md")):
        files[path.name] = path.read_text(encoding="utf-8").strip()
    return files


def format_kb_context(kb_files: dict[str, str]) -> str:
    return "\n\n".join(
        f"=== SOURCE: kb/{name} ===\n{content}" for name, content in kb_files.items()
    )


def load_system_prompt(prompt_file: Path) -> str:
    return prompt_file.read_text(encoding="utf-8").strip()


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def verify_citations(citations: list[Citation], kb_files: dict[str, str]) -> tuple[bool, str]:
    if not citations:
        return False, "No supporting KB citations provided."

    for c in citations:
        fname = Path(c.source_file).name
        source_text = kb_files.get(fname)
        if source_text is None:
            return False, f"Unknown source_file '{c.source_file}'."
        if _normalize_ws(c.quote) not in _normalize_ws(source_text):
            return False, f"Quote not found verbatim in kb/{fname}."

    return True, ""


def matches_high_risk_text(question: str, category: str) -> str | None:
    if category in ALWAYS_HUMAN_CATEGORIES:
        return f"Category '{category}' requires mandatory human review."
    for pattern in HIGH_RISK_PATTERNS:
        if re.search(pattern, question, flags=re.IGNORECASE):
            return f"Question matched high-risk policy pattern ({pattern})."
    return None


def evaluate_question(
    kb_files: dict[str, str],
    kb_text: str,
    system_prompt: str,
    item: dict,
    attempt_all: bool = False,
) -> dict:
    category = item.get("category", "")

    risk_reason = matches_high_risk_text(item["question"], category)

    # attempt_all is not recommended for production use, but can be useful for capturing raw hallucination attempts in audit_log.json
    if risk_reason and not attempt_all:
        print(f"Skipping question {item['id']} due to high-risk policy: {risk_reason}")

        return {
            "question_id": item["id"],
            "category": category,
            "question": item["question"],
            "status": "needs_human",
            "escalation_source": "deterministic_policy",
            "answer": None,
            "citations": [],
            "human_review_reason": risk_reason,
        }
    
    user_prompt = (
        f"Knowledge Base:\n{kb_text}\n\n"
        f"Question ID: {item['id']}\n"
        f"Category: {item.get('category', 'general')}\n"
        f"Question: {item['question']}\n"
    )

    response = chat(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        format=QuestionnaireResponse.model_json_schema(),
        options={"temperature": 0},
    )

    parsed = QuestionnaireResponse.model_validate_json(response.message.content)  # type: ignore


    quotes_ok, quote_reason = verify_citations(parsed.citations, kb_files)

    escalation_source: str | None = None

    if risk_reason:
        # Deterministic rule applies regardless of what the model returned
        escalation_source = "deterministic_policy" if parsed.status == "needs_human" else "code_override_policy"
        parsed.status = "needs_human"
        parsed.answer = None
        parsed.human_review_reason = risk_reason
    elif parsed.status == "answered" and not quotes_ok:
        escalation_source = "code_override_citation"
        parsed.status = "needs_human"
        parsed.answer = None
        parsed.human_review_reason = f"Escalated due to citation check: {quote_reason}"
    elif parsed.status == "needs_human":
        escalation_source = "llm"

    print(f"Question {item['id']} evaluated with status '{parsed.status}' (escalation_source={escalation_source})")
    return {
        "question_id": item["id"],
        "category": category,
        "question": item["question"],
        "status": parsed.status,
        "escalation_source": escalation_source,
        "answer": parsed.answer,
        "citations": [c.model_dump() for c in parsed.citations],
        "human_review_reason": parsed.human_review_reason,
    }


def main() -> None:
    kb_files = load_kb_files(KB_DIR)
    kb_text = format_kb_context(kb_files)
    system_prompt = load_system_prompt(SYSTEM_PROMPT_FILE)
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))

    system_prompt_sample = "strict-grounded-grc-v1"
    kb_hash = hashlib.sha256(kb_text.encode("utf-8")).hexdigest()[:12]
    prompt_hash = hashlib.sha256(system_prompt_sample.encode("utf-8")).hexdigest()[:12]

    args = parse_args()
    # attempt_all is not recommended for production use, but can be useful for capturing raw hallucination attempts in audit_log.json
    results = [
        evaluate_question(
            kb_files,
            kb_text,
            system_prompt,
            q,
            attempt_all=args.attempt_all,
        )
        for q in questions
    ]

    answered_count = sum(1 for r in results if r["status"] == "answered")
    human_count = sum(1 for r in results if r["status"] == "needs_human")
    code_escalations = sum(1 for r in results if r["escalation_source"] is not None)

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": MODEL_NAME,
        "kb_sha256_12": kb_hash,
        "system_prompt_sha256_12": prompt_hash,
        "summary": {
            "total": len(results),
            "answered": answered_count,
            "needs_human": human_count,
            "code_escalations": code_escalations,
        },
        "results": results,
    }

    OUTPUT_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload["summary"], indent=2))
    print(f"Wrote evidence log to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()