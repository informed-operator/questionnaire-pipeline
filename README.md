# questionnaire-pipeline

> **Note:** This is a prototype using fictionalized knowledge base (KB) files. In a production environment, internal compliance and architecture KBs would **not** be stored in a public repository—they would live in an access-controlled source with clear ownership and provenance tracking. The knowledge base files used by this prototype are not in version control. However, the repository contains examples that can be used to get started with running this locally.

`questionnaire-pipeline` drafts answers to security and compliance readiness questions (CSA CAIQ subset) grounded in a local Markdown knowledge base (`kb/`). Rather than treating LLMs as autonomous questionnaire solvers, the pipeline enforces deterministic citation checks and hard escalation boundaries—delegating routine control lookups to a local model (`llama3.2:3b` via Ollama) while routing high-risk or under-documented domains to human reviewers.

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

`answer_questionnaire` writes the answers to `audit_log.json`. Hand-grade these results to create `graded_results.csv`. An example CSV can be found in the `examples` folder. The columns are `question_id`, `grade`, `human_expected`, and `notes`.

The grade can be:

`correct` - If the answer is found in the KB, the source is cited correctly with the correct file name. If the answer is not found in the KB, an acknowledgement of such and a note that human review is required. If the question category is high-risk, a note that human review is required.

`partial` - If the answer is found in the KB, but does not completely answer the question, or the wrong (possibly non-existent) file is cited. If the question is completely answered in the KB, but the LLM (overcautiously) deems the question as requiring human review.

`wrong` - If the LLM finds a source that **completely** answers the question, but the LLM determines review is still necessary.

Run `score_results.py`, which will evaluate the grade CSV.

## Error Analysis & Evaluation Summary

Across **24 hand-graded CSA CAIQ questions** (a small subset of CAIQ v4), the pipeline achieved **54.2% strict accuracy** (`13/24` correct, `7/24` partial, `4/24` wrong) with a **100% verified citation rate (`8/8`)** across rows marked `answered` (`8/14` or `57.1%` verbatim quote and valid-file match across all rows that emitted a citation).

The model performed reliably on explicit, single-control technical and continuity items (such as periodic backups, exception procedures, standard encryption, and environment separation) where answers map directly to a KB passage, and struggled most on **over-escalation despite relevant KB context and invented `source_file` paths** (`kb/asset_classification.md`, `kb/data_classification.md`, `kb/security_awareness.md`). Running with `--attempt-all` produced the same outcome as the default gated run, showing that model abstention and deterministic citation verification held boundaries even without pre-LLM gating. Consequently, high-risk domains and ungrounded claims are routed to human review rather than interpolated.

### Evaluation Breakdown (24 Hand-Graded Questions)

| Question Category | Graded | Correct | Partial | Wrong | Escalated (`needs_human`) | Primary Failure / Routing Pattern |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Technical Controls** | 7 | 4 | 1 | 2 | 4 | Strong on encryption, backups/exceptions, and policy governance; misses baseline drift alerts (`CCC-07.1`), CMEK (`CEK-08.1`), and SDLC/key-duration quote checks (`AIS-04.1`, `IAM-10.1`) |
| **Access Control** | 3 | 1 | 2 | 0 | 2 | Escalates offboarding asset return (`HRS-05.1`); invents `kb/security_awareness.md` on `HRS-11.1` and gets partial rubric score on `IAM-05.1` |
| **Continuity (BCP/DRP)** | 2 | 1 | 1 | 0 | 1 | Exact hit on periodic backups (`BCR-08.1`); escalates `BCR-06.1` (DR plan testing/exercise cadence) |
| **Architecture** | 9 | 4 | 3 | 2 | 7 | Solid on production/non-production separation (`I&S-05.1`); invents filenames on `DCS-06.1` & `DSP-04.1` and escalates on `AIS-08.1`, `GRC-03.1`, `IPY-02.1`, `I&S-06.1` |
| **Incident History** | 1 | 1 | 0 | 0 | 1 | Hard-gated to human review (`DSP-18.1` via `ALWAYS_HUMAN_CATEGORIES`) |
| **Contractual SLAs** | 0 | 0 | 0 | 0 | 0 | No items in this 24-question subset; high-risk SLA/contract items remain hard-gated |
| **Certifications & Audits** | 2 | 2 | 0 | 0 | 2 | Covers `A&A-01.1` (answered) plus `A&A-02.1` (hard-gated via `ALWAYS_HUMAN_CATEGORIES`) |
| **Total** | **24** | **13** | **7** | **4** | **16** | **Verified quote match rate: 100% on `answered` rows (`8/8`); `8/14` across all cited rows** |

---

## Three Failure Examples & Root Causes

*(Derived from `audit_log.json` and `graded_results.csv`.)*

### 1. BCR-06.1 - partial
- **Question:** `"Are the business continuity and operational resilience plans exercised and tested at least annually and when significant changes occur?"`
- **Model Output:** `"Continuity & Policy Governance: Information security, operational, and business continuity policies and procedures are established, documented, approved, communicated, applied, evaluated, and maintained, and are reviewed and updated at least annually or upon significant organizational changes."` (placed in `human_review_reason` with `citations: []`)
- **What Went Wrong:** The model put a policy-review line inside `human_review_reason` instead of `citations`, while `BCR-06.1` specifically asks whether plans are *exercised and tested* at least annually—a detail not documented in the KB.
- **Mitigation:** Keep `BCR-06.1` routed to human review for DR test/exercise verification, and scrub stray policy text from `human_review_reason` so escalation reasons stay focused on what is missing.

### 2. DSP-04.1 - partial
- **Question:** `"Is data classified according to type and sensitivity levels?"`
- **Model Output:** `"Data is classified by sensitivity tier and mapped across application services, databases, and object storage boundaries."` (attributed to `kb/data_classification.md`)
- **What Went Wrong:** The quote existed in `kb/architecture.md`, but the model fabricated a nonexistent filename (`kb/data_classification.md`), triggering `code_override_citation` and escalating to `needs_human`.
- **Mitigation:** Pass the explicit allowlist of KB filenames in the system prompt and enforce a strict filename check in `verify_citations()` before accepting any answer.

### 3. IAM-10.1 - wrong
- **Question:** `"Is an access process defined and implemented to ensure privileged access roles and rights are granted for a limited period?"`
- **Model Output:** `"Emergency break-glass requests require a valid incident ticket ID (INC-XXXX) and a maximum duration of 2 hours."` (attributed to `kb/access_control.md`)
- **What Went Wrong:** `verify_citations()` flagged the quote as not verbatim in `kb/access_control.md`, overriding a valid 2-hour temporary access rule to `needs_human`.
- **Mitigation:** Normalize whitespace, punctuation, and line breaks during citation verification (while still checking exact file provenance and substring match) so minor formatting differences don't cause false overrides.

---

## Human-Review Boundary Rule

Any questionnaire item involving incident or breach history, binding contractual commitments (such as SLAs, liability caps, or custom audit rights), or third-party certifications and attestations (such as SOC 2, ISO 27001, or ISO 42001) routes directly to a human owner regardless of knowledge base matches, because those answers create external legal or regulatory exposure that requires current, point-in-time verification. For all remaining technical and operational questions, the pipeline may draft an answer only when every factual claim is backed by a verified verbatim citation from the canonical knowledge base; any item lacking an exact supporting passage, requiring inference across partial policies, or falling outside explicit documentation boundaries is automatically flagged `needs_human` rather than interpolated. 

> The default behavior of `answer_questionnaire` is to bypass the LLM for questions in these categories. If you are interested in seeing how the LLM would answer, run `python answer_questionnaire.py --attempt-all`.

---

## Time & Cost Comparison (24-Question CAIQ Subset)

| Metric | Manual Baseline (Est.) | `questionnaire-pipeline` (Local Ollama) | Notes |
| :--- | :--- | :--- | :--- |
| **Drafting / Execution Time** | ~3.0 – 5.0 hours (~3–5 min/question) | ~2 – 4 minutes batch runtime (`llama3.2:3b`) | Hardware-dependent; runs locally with zero external data egress |
| **Human Review & Escalation** | Included above (full manual lookup) | ~30 – 45 minutes (`16` escalations + citation spot-check) | Reviewer verifies cited passages and answers `needs_human` items |
| **Total Turnaround** | ~3.0 – 5.0 hours | **~35 – 50 minutes** | Roughly **4x–6x faster** end-to-end while keeping human sign-off on high-risk rows |
| **LLM API Cost** | $0.00 | **$0.00** (local inference via Ollama) | Cloud API equivalent (~150k input + ~15k output tokens) would typically run ~$0.15–$0.60/questionnaire |