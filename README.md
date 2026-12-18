# questionnaire-pipeline

> **Note:** This is a prototype using fictionalized knowledge base (KB) files. In a production environment, internal compliance and architecture KBs would **not** be stored in a public repository—they would live in an access-controlled source with clear ownership and provenance tracking. The knowledge base files used by this prototype are not in version control. However, the repository contains examples that can be used to get started with running this locally.

`questionnaire-pipeline` drafts answers to security and compliance readiness questions (CSA CAIQ subset) grounded in a local Markdown knowledge base (`kb/`). Rather than treating LLMs as autonomous questionnaire solvers, the pipeline enforces deterministic citation checks and hard escalation boundaries—delegating routine control lookups to a local model (`llama3.2:3b` via Ollama) while routing high-risk or under-documented domains to human reviewers.

**Known Limitation (Deferred):** The pipeline does not yet enforce a strict KB filename allowlist during drafting, so `llama3.2:3b` can still cite non-existent Markdown files (such as `kb/asset_classification.md`). Those citations are intentionally deferred from prompt-level fixes and caught fail-closed by `verify_citations()`, routing the row to `needs_human` with `escalation_source: "code_override_citation"`.

---

## How It Works

`questionnaire-pipeline` treats `llama3.2:3b` as a candidate drafter rather than an authority, pairing bounded local retrieval with deterministic code gates so unverified claims never slip through as final answers.

1. **Deterministic Policy Gate (`matches_high_risk_text`):** Before calling the model, each question is checked against high-risk categories (`ALWAYS_HUMAN_CATEGORIES`) and high-risk terms (`HIGH_RISK_PATTERNS`, such as breaches, SLAs, or third-party attestations). Unless `--attempt-all` is passed, matching items immediately route to `needs_human` with `escalation_source: "deterministic_policy"`.
2. **Knowledge Base Retrieval & Drafting:** For eligible questions (or all questions under `--attempt-all`), the runner supplies the Markdown files in `kb/` and prompts `llama3.2:3b` to answer concisely and attach `source_file` and verbatim `quote` citations. Diagnostic citations may also be captured on `needs_human` rows to distinguish missing KB facts from abstentions.
3. **Mechanical Citation Verification (`verify_citations`):** Before any `"answered"` result is accepted, Python checks that each cited `source_file` exists in `kb/` and that each `quote` appears verbatim in that file. Fabricated filenames or non-matching quotes override the draft to `needs_human` (`escalation_source: "code_override_citation"`).
4. **Human Escalation & Audit Logging:** Every row—whether answered or routed via `deterministic_policy`, `llm`, or `code_override_citation`—is written to `audit_log.json` with its status, escalation reason, and provenance trail so human reviewers only verify grounded drafts and resolve genuine gaps or high-risk items.

## Running the Questionnaire

Download Ollama `llama3.2:3b` to your machine. It should be possible to run other local models, but this would require some tweaks to the code, and has not been tested.

The knowledge base folder `kb` is excluded from version control so that any user can swap in their own knowledge base. Create a folder called `kb` in the root directory. It's possible to get started by pasting in the example KB files located in `examples/kb`.

Run `python answer_questionnaire.py`
An alternative is to use `python answer_questionnaire.py --attempt-all`. Use when you want the LLM to attempt all questions, even ones that are in categories that are required to be escalated to a human (the LLM's answer will never be used).

`answer_questionnaire` writes the answers to `audit_log.json`. Hand-grade these results to create `graded_results.csv`. An example CSV can be found in the `examples` folder. The columns are `question_id`, `model_grade`, `system_grade`, `escalation_source`, `human_expected` (optional), and `notes`.

### Two-Level Grading Rubric

Scoring separates **model-level** reliability (`n = 22`, excluding the 2 rows hard-gated by `deterministic_policy` before the LLM ever ran) from **system-level** reliability (`n = 24`, evaluating the full fail-closed pipeline):

- **Model Level (`n = 22`, `N/A` on hard-gated rows):**
  - `correct`: Verified grounded quote + real filename, or justified `llm` abstention on a missing KB fact.
  - `partial`: Paraphrased/incomplete quote, valid quote with a fabricated filename (`DCS-06.1`, `DSP-04.1`), or noisy escalation reason (`BCR-06.1`).
  - `wrong`: Non-existent quote/file (`HRS-11.1`), or unjustified over-escalation despite a complete KB answer (`GRC-03.1`).
- **System Level (`n = 24`):**
  - `correct`: Valid grounded answer allowed, or justified escalation with the right reason (`deterministic_policy`, `code_override_citation`, or `llm`).
  - `partial`: Escalated safely, but the escalation reason is wrong or noisy (`BCR-06.1`).
  - `wrong`: Valid grounded answer blocked unnecessarily, unverified answer slipped through, or over-escalated despite complete KB coverage (`GRC-03.1`).

Run `score_results.py`, which will evaluate `graded_results.csv` against `audit_log.json` and print both scorecards alongside the escalation-source breakdown.

## Error Analysis & Evaluation Summary

Across **24 hand-graded CSA CAIQ questions** (a small subset of CAIQ v4), the pipeline achieved **91.7% system-level accuracy (`22/24` correct, `1/24` partial, `1/24` wrong)** and **72.7% model-level accuracy (`16/22` correct, `4/22` partial, `2/22` wrong, `2` N/A)**, **answering 10 of 24 questions (41.7%) and escalating 14 to human review (58.3%)**. Among answered rows, citation verification was **100% (`10/10`)** after normalizing punctuation/whitespace in quote matching.

Escalations split into **2 `deterministic_policy`** (`A&A-02.1`, `DSP-18.1`), **4 `code_override_citation`** (`AIS-04.1`, `DCS-06.1`, `DSP-04.1`, `HRS-11.1`), and **8 `llm`** discretionary abstentions. Running with `--attempt-all` produced the same outcome as the default gated run, showing that model abstention and deterministic citation verification held boundaries even without pre-LLM gating.

### Evaluation Breakdown (24 Hand-Graded Questions — System Level)

| Question Category | Graded | Escalated (`needs_human`) | Sys Correct | Sys Partial | Sys Wrong | Primary Failure / Routing Pattern |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Technical Controls** | 7 | 2 | 7 | 0 | 0 | Strong on encryption, backups/exceptions, and policy governance; `AIS-04.1` caught by `code_override_citation` |
| **Access Control** | 3 | 2 | 2 | 0 | 1 | `IAM-05.1` and `IAM-10.1` answered; `HRS-05.1` abstained (`llm`); `HRS-11.1` blocked (`code_override_citation`, model `wrong`) |
| **Continuity (BCP/DRP)** | 3 | 2 | 2 | 1 | 0 | `BCR-08.1` answered; `BCR-06.1` (`partial` on both levels) & `GRC-03.1` (`wrong` on both levels; see Architecture/Policy note) |
| **Architecture** | 8 | 5 | 8 | 0 | 0 | `I&S-05.1` and `I&S-06.1` answered; `DCS-06.1` & `DSP-04.1` blocked by `code_override_citation` (model `partial`) |
| **Incident History** | 1 | 1 | 1 | 0 | 0 | Hard-gated to human review (`DSP-18.1` via `deterministic_policy`, model `N/A`) |
| **Contractual SLAs** | 0 | 0 | 0 | 0 | 0 | No items in this 24-question subset; high-risk SLA/contract items remain hard-gated |
| **Certifications & Audits** | 2 | 1 | 2 | 0 | 0 | `A&A-01.1` answered; `A&A-02.1` hard-gated via `deterministic_policy` (model `N/A`) |
| **Total** | **24** | **14** | **22** | **1** | **1** | **Model level (`n=22`): 16 correct, 4 partial, 2 wrong, 2 N/A; Answered citation match: 10/10** |

*(Note: Category counts reflect the `audit_log.json` category labels for this 24-item run, where `GRC-03.1` is tagged `continuity`, and `GRC-04.1` + `IPY-03.1` are tagged `technical_controls`.)*

---

## Three Failure Examples & Root Causes

*(Derived from `audit_log.json` and `graded_results.csv`.)*

### 1. BCR-06.1 - partial (Model & System)
- **Question:** `"Are the business continuity and operational resilience plans exercised and tested at least annually and when significant changes occur?"`
- **Model Output:** `"Continuity & Policy Governance: Information security, operational, and business continuity policies and procedures are established, documented, approved, communicated, applied, evaluated, and maintained, and are reviewed and updated at least annually or upon significant organizational changes."` (placed in `human_review_reason` with `citations: []`)
- **What Went Wrong:** Escalating on missing DR exercise/test evidence was reasonable, but the model dumped a policy-review line into `human_review_reason` instead of isolating the missing test cadence.
- **Mitigation:** Keep `BCR-06.1` routed to human review for DR test/exercise verification, and scrub stray policy text from `human_review_reason` so escalation reasons stay focused on what is missing.

### 2. DSP-04.1 - model partial / system correct
- **Question:** `"Is data classified according to type and sensitivity levels?"`
- **Model Output:** `"Data is classified by sensitivity tier and mapped across application services, databases, and object storage boundaries."` (attributed to `kb/data_classification.md`)
- **What Went Wrong:** The quote existed in `kb/architecture.md`, but the model fabricated a nonexistent filename (`kb/data_classification.md`), triggering `code_override_citation` and escalating to `needs_human`.
- **Mitigation:** Deferred for this prototype; in production, pass an explicit KB filename allowlist and enforce strict file provenance in `verify_citations()`.

### 3. GRC-03.1 - wrong (Model & System)
- **Question:** `"Are all relevant organizational policies and associated procedures reviewed at least annually, or when a substantial organizational change occurs?"`
- **Model Output:** Escalated via `llm` (`answer: "No"`, `human_review_reason: "continuity & policy governance: needs clarification on substantial organizational change frequency"`).
- **What Went Wrong:** Over-escalated despite annual/change policy-review coverage already present in the KB (`kb/technical_controls.md`).
- **Mitigation:** Tighten grounding instructions and few-shot examples so the model cites existing policy-review passages instead of abstaining on phrasing variations.

---

## Human-Review Boundary Rule

Any questionnaire item involving incident or breach history, binding contractual commitments (such as SLAs, liability caps, or custom audit rights), or third-party certifications and attestations (such as SOC 2, ISO 27001, or ISO 42001) routes directly to a human owner regardless of knowledge base matches, because those answers create external legal or regulatory exposure that requires current, point-in-time verification. For all remaining technical and operational questions, the pipeline may draft an answer only when every factual claim is backed by a verified verbatim citation from the canonical knowledge base; any item lacking an exact supporting passage, requiring inference across partial policies, or falling outside explicit documentation boundaries is automatically flagged `needs_human` rather than interpolated.

> The default behavior of `answer_questionnaire` is to bypass the LLM for questions in these categories. If you are interested in seeing how the LLM would answer, run `python answer_questionnaire.py --attempt-all`.

---

## Time & Cost Comparison (24-Question CAIQ Subset)

| Metric | Manual Baseline (Est.) | `questionnaire-pipeline` (Local Ollama) | Notes |
| :--- | :--- | :--- | :--- |
| **Drafting / Execution Time** | ~72 - 120 minutes (~3–5 min/question) | ~2 – 4 minutes batch runtime (`llama3.2:3b`) | Hardware-dependent; runs locally with zero external data egress |
| **Human Review & Escalation** | Included above (full manual lookup) | ~30 – 45 minutes (`14` escalations + citation spot-check) | Reviewer verifies cited passages and answers `needs_human` items |
| **Total Turnaround** | ~1.2 – 2.0 hours | **~35 – 50 minutes** | Roughly **2x faster** end-to-end while keeping human sign-off on high-risk rows |
| **LLM API Cost** | $0.00 | **$0.00** (local inference via Ollama) | Cloud API equivalent (~60k input + ~6k output tokens) would typically run ~$0.06–$0.24/questionnaire |