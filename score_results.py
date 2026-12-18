from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).parent
KB_DIR = BASE_DIR / "kb"
AUDIT_LOG_FILE = BASE_DIR / "audit_log.json"
GRADED_CSV_FILE = BASE_DIR / "graded_results.csv"

VALID_GRADES = {"correct", "partial", "wrong"}
VALID_MODEL_GRADES = VALID_GRADES | {"n/a"}


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def load_kb_files(kb_dir: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(kb_dir.glob("*.md")):
        files[path.name] = path.read_text(encoding="utf-8")
    return files


def check_row_citations(citations: list[dict], kb_files: dict[str, str]) -> tuple[int, int]:
    """Return (valid_citations, total_citations) for an answered row."""
    if not citations:
        return 0, 0
    valid = 0
    for c in citations:
        fname = Path(str(c.get("source_file", ""))).name
        quote = str(c.get("quote", ""))
        source_text = kb_files.get(fname)
        if source_text and quote.strip() and _normalize_ws(quote) in _normalize_ws(source_text):
            valid += 1
    return valid, len(citations)


def parse_bool(val: str | bool | None) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in {"1", "true", "yes", "y"}


def _normalize_model_grade(raw: str | None, fallback_grade: str | None, qid: str) -> str:
    val = (raw or "").strip().lower()
    if val in {"", "na", "none", "null"}:
        return "n/a"
    if val not in VALID_MODEL_GRADES:
        if fallback_grade in VALID_GRADES:
            return fallback_grade
        raise ValueError(
            f"Invalid model_grade '{raw}' for question_id '{qid}'. "
            f"Expected one of {sorted(VALID_MODEL_GRADES)}."
        )
    return val


def _normalize_system_grade(raw: str | None, fallback_grade: str | None, qid: str) -> str:
    val = (raw or "").strip().lower() or (fallback_grade or "").strip().lower()
    if val not in VALID_GRADES:
        raise ValueError(
            f"Invalid system_grade '{raw}' for question_id '{qid}'. "
            f"Expected one of {sorted(VALID_GRADES)}."
        )
    return val


def load_grades(csv_path: Path) -> dict[str, dict]:
    grades: dict[str, dict] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            qid = (row.get("question_id") or "").strip()
            if not qid:
                continue

            legacy_grade = (row.get("grade") or "").strip().lower() or None
            if legacy_grade is not None and legacy_grade not in VALID_GRADES:
                raise ValueError(
                    f"Invalid grade '{legacy_grade}' for question_id '{qid}'. "
                    f"Expected one of {sorted(VALID_GRADES)}."
                )

            has_two_level = ("model_grade" in row and row.get("model_grade") is not None) or (
                "system_grade" in row and row.get("system_grade") is not None
            )
            if has_two_level:
                model_grade = _normalize_model_grade(row.get("model_grade"), legacy_grade, qid)
                system_grade = _normalize_system_grade(row.get("system_grade"), legacy_grade, qid)
            else:
                if legacy_grade is None:
                    raise ValueError(f"Missing grade columns for question_id '{qid}'.")
                model_grade = legacy_grade
                system_grade = legacy_grade

            esc_source = (row.get("escalation_source") or "").strip()
            raw_expected = row.get("human_expected")
            has_expected_col = raw_expected is not None and str(raw_expected).strip() != ""

            grades[qid] = {
                "model_grade": model_grade,
                "system_grade": system_grade,
                "escalation_source": esc_source or None,
                "human_expected": parse_bool(raw_expected) if has_expected_col else None,
                "notes": (row.get("notes") or "").strip(),
            }
    return grades


def pct(num: int, den: int) -> str:
    if den == 0:
        return "n/a (0)"
    return f"{(num / den) * 100:.1f}% ({num}/{den})"


def _print_grade_block(title: str, rows: list[dict], key: str) -> None:
    n = len(rows)
    c = sum(1 for x in rows if x[key] == "correct")
    p = sum(1 for x in rows if x[key] == "partial")
    w = sum(1 for x in rows if x[key] == "wrong")
    print(f"{title} (n={n}):")
    print(f"  correct: {pct(c, n)} | partial: {pct(p, n)} | wrong: {pct(w, n)}")


def main() -> None:
    audit_data = json.loads(AUDIT_LOG_FILE.read_text(encoding="utf-8"))
    grades = load_grades(GRADED_CSV_FILE)
    kb_files = load_kb_files(KB_DIR)

    results = audit_data.get("results", [])
    joined: list[dict] = []
    missing_grades: list[str] = []

    for r in results:
        qid = r["question_id"]
        if qid not in grades:
            missing_grades.append(qid)
            continue

        g = grades[qid]
        status = r.get("status", "")
        citations = r.get("citations", [])

        valid_cites, total_cites = (0, 0)
        if status == "answered":
            valid_cites, total_cites = check_row_citations(citations, kb_files)

        actual_human = status == "needs_human"
        audit_esc = (r.get("escalation_source") or "").strip() or None
        esc_source = g["escalation_source"] or audit_esc or ("none" if not actual_human else "unspecified")

        # Prefer explicit human_expected if provided; otherwise infer from escalation_source
        if g["human_expected"] is not None:
            expected_human = g["human_expected"]
            routing_Comparable = True
        elif esc_source in {"deterministic_policy", "code_override_citation", "llm"}:
            expected_human = actual_human
            routing_Comparable = False
        else:
            expected_human = False
            routing_Comparable = False

        false_negative = routing_Comparable and (not actual_human) and expected_human
        false_positive = routing_Comparable and actual_human and (not expected_human)

        joined.append(
            {
                "question_id": qid,
                "category": r.get("category") or "uncategorized",
                "question": r.get("question", ""),
                "status": status,
                "model_grade": g["model_grade"],
                "system_grade": g["system_grade"],
                "escalation_source": esc_source,
                "expected_human": expected_human,
                "actual_human": actual_human,
                "routing_comparable": routing_Comparable,
                "false_negative": false_negative,
                "false_positive": false_positive,
                "valid_cites": valid_cites,
                "total_cites": total_cites,
                "notes": g["notes"],
            }
        )

    total_graded = len(joined)
    model_rows = [x for x in joined if x["model_grade"] != "n/a"]
    model_na_cnt = total_graded - len(model_rows)

    answered_rows = [x for x in joined if x["status"] == "answered"]
    rows_with_valid_cite = sum(
        1 for x in answered_rows if x["total_cites"] > 0 and x["valid_cites"] == x["total_cites"]
    )
    sum_valid_cites = sum(x["valid_cites"] for x in answered_rows)
    sum_total_cites = sum(x["total_cites"] for x in answered_rows)

    esc_counts = Counter(x["escalation_source"] for x in joined if x["actual_human"])
    esc_total = sum(esc_counts.values())

    print("=== OVERALL SUMMARY ===")
    print(f"Graded items:            {total_graded} (model N/A / gated: {model_na_cnt})")
    if missing_grades:
        print(f"Ungraded in audit_log:   {len(missing_grades)} ({', '.join(missing_grades)})")
    print(f"Answered (verified):     {pct(len(answered_rows), total_graded)}")
    print(f"Escalated (needs_human): {pct(esc_total, total_graded)}")
    _print_grade_block("Model-level grades", model_rows, "model_grade")
    _print_grade_block("System-level grades", joined, "system_grade")
    print(
        f"Citation quote validity: {pct(sum_valid_cites, sum_total_cites)} (quotes), "
        f"{pct(rows_with_valid_cite, len(answered_rows))} (answered rows 100% verified)"
    )

    comparable_rows = [x for x in joined if x["routing_comparable"]]
    if comparable_rows:
        fn_cnt = sum(1 for x in comparable_rows if x["false_negative"])
        fp_cnt = sum(1 for x in comparable_rows if x["false_positive"])
        routing_match_cnt = sum(1 for x in comparable_rows if x["expected_human"] == x["actual_human"])
        print(f"Human-routing match:     {pct(routing_match_cnt, len(comparable_rows))}")
        print(f"Missed escalations (FN): {fn_cnt} | Over-escalations (FP): {fp_cnt}")

    print("\n=== ESCALATIONS BY SOURCE ===")
    for src in sorted(esc_counts):
        print(f"- {src:<24} {esc_counts[src]}")

    by_cat: dict[str, list[dict]] = defaultdict(list)
    for row in joined:
        by_cat[row["category"]].append(row)

    print("\n=== BREAKDOWN BY CATEGORY (SYSTEM LEVEL) ===")
    for cat in sorted(by_cat):
        rows = by_cat[cat]
        n = len(rows)
        c = sum(1 for x in rows if x["system_grade"] == "correct")
        p = sum(1 for x in rows if x["system_grade"] == "partial")
        w = sum(1 for x in rows if x["system_grade"] == "wrong")
        esc = sum(1 for x in rows if x["actual_human"])
        print(
            f"- {cat:<22} total={n:<2} esc={esc:<2} | "
            f"sys_correct={c:<2} sys_partial={p:<2} sys_wrong={w:<2}"
        )

    failures = [
        x
        for x in joined
        if x["system_grade"] in {"partial", "wrong"} or x["model_grade"] in {"partial", "wrong"}
    ]
    print(f"\n=== FAILURE CANDIDATES ({len(failures)} with partial/wrong at model or system level) ===")
    for x in failures:
        note_str = f" — {x['notes']}" if x["notes"] else ""
        print(
            f"- {x['question_id']} ({x['category']}) "
            f"[model={x['model_grade']}, sys={x['system_grade']}, src={x['escalation_source']}]: "
            f"{x['question']}{note_str}"
        )


if __name__ == "__main__":
    main()