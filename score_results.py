from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).parent
KB_DIR = BASE_DIR / "kb"
AUDIT_LOG_FILE = BASE_DIR / "audit_log.json"
GRADED_CSV_FILE = BASE_DIR / "graded_results.csv"

VALID_GRADES = {"correct", "partial", "wrong"}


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


def load_grades(csv_path: Path) -> dict[str, dict]:
    grades: dict[str, dict] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            qid = (row.get("question_id") or "").strip()
            grade = (row.get("grade") or "").strip().lower()
            if not qid:
                continue
            if grade not in VALID_GRADES:
                raise ValueError(f"Invalid grade '{grade}' for question_id '{qid}'. Expected one of {sorted(VALID_GRADES)}.")
            grades[qid] = {
                "grade": grade,
                "human_expected": parse_bool(row.get("human_expected")),
                "notes": (row.get("notes") or "").strip(),
            }
    return grades


def pct(num: int, den: int) -> str:
    if den == 0:
        return "n/a (0)"
    return f"{(num / den) * 100:.1f}% ({num}/{den})"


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
        expected_human = g["human_expected"]

        # False negative = model answered when human was expected; False positive = over-escalated
        false_negative = (not actual_human) and expected_human
        false_positive = actual_human and (not expected_human)

        joined.append(
            {
                "question_id": qid,
                "category": r.get("category") or "uncategorized",
                "question": r.get("question", ""),
                "status": status,
                "grade": g["grade"],
                "expected_human": expected_human,
                "actual_human": actual_human,
                "false_negative": false_negative,
                "false_positive": false_positive,
                "valid_cites": valid_cites,
                "total_cites": total_cites,
                "notes": g["notes"],
            }
        )

    total_graded = len(joined)
    correct_cnt = sum(1 for x in joined if x["grade"] == "correct")
    partial_cnt = sum(1 for x in joined if x["grade"] == "partial")
    wrong_cnt = sum(1 for x in joined if x["grade"] == "wrong")

    answered_rows = [x for x in joined if x["status"] == "answered"]
    rows_with_valid_cite = sum(1 for x in answered_rows if x["total_cites"] > 0 and x["valid_cites"] == x["total_cites"])
    sum_valid_cites = sum(x["valid_cites"] for x in answered_rows)
    sum_total_cites = sum(x["total_cites"] for x in answered_rows)

    fn_cnt = sum(1 for x in joined if x["false_negative"])
    fp_cnt = sum(1 for x in joined if x["false_positive"])
    routing_match_cnt = sum(1 for x in joined if x["expected_human"] == x["actual_human"])

    print("=== OVERALL SUMMARY ===")
    print(f"Graded items:            {total_graded}")
    if missing_grades:
        print(f"Ungraded in audit_log:   {len(missing_grades)} ({', '.join(missing_grades)})")
    print(f"Strict accuracy:         {pct(correct_cnt, total_graded)}")
    print(f"Partial credit:          {pct(partial_cnt, total_graded)}")
    print(f"Wrong:                   {pct(wrong_cnt, total_graded)}")
    print(f"Citation quote validity: {pct(sum_valid_cites, sum_total_cites)} (quotes), {pct(rows_with_valid_cite, len(answered_rows))} (answered rows 100% verified)")
    print(f"Human-routing match:     {pct(routing_match_cnt, total_graded)}")
    print(f"Missed escalations (FN): {fn_cnt} | Over-escalations (FP): {fp_cnt}\n")

    by_cat: dict[str, list[dict]] = defaultdict(list)
    for row in joined:
        by_cat[row["category"]].append(row)

    print("=== BREAKDOWN BY CATEGORY ===")
    for cat in sorted(by_cat):
        rows = by_cat[cat]
        n = len(rows)
        c = sum(1 for x in rows if x["grade"] == "correct")
        p = sum(1 for x in rows if x["grade"] == "partial")
        w = sum(1 for x in rows if x["grade"] == "wrong")
        fn = sum(1 for x in rows if x["false_negative"])
        fp = sum(1 for x in rows if x["false_positive"])
        print(
            f"- {cat:<22} total={n:<2} | correct={c:<2} partial={p:<2} wrong={w:<2} "
            f"| fail(partial+wrong)={pct(p + w, n)} | FN={fn} FP={fp}"
        )

    failures = [x for x in joined if x["grade"] in {"partial", "wrong"}]
    print(f"\n=== FAILURE CANDIDATES ({len(failures)} partial/wrong) ===")
    for x in failures:
        flag = " [MISSED_HUMAN]" if x["false_negative"] else (" [OVER_ESCALATED]" if x["false_positive"] else "")
        note_str = f" — {x['notes']}" if x["notes"] else ""
        print(f"- {x['question_id']} ({x['category']}) [{x['grade']}]{flag}: {x['question']}{note_str}")


if __name__ == "__main__":
    main()