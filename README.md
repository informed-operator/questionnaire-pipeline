# questionnaire-pipeline

> **Note:** This is a portfolio prototype using synthetic/fictionalized knowledge base (KB) files. In a production environment, internal compliance and architecture KBs would **not** be stored in a public repository—they would live in an access-controlled source with clear ownership and provenance tracking.

`questionnaire-pipeline` drafts answers to security and compliance readiness questions grounded in a local Markdown knowledge base (`kb/`). Questions are supplied via JSON (`questions.json`), evaluated by a Python runner (`answer_questionnaire.py`) against a local LLM via Ollama (`llama3.2:3b` by default) to keep sensitive compliance data on-premises, and written with metadata and SHA-256 hashes to `audit_log.json`.

### Guardrails & Human-in-the-Loop
- **Grounded responses only:** System instructions require answers to be supported by the KB without guessing or extrapolating, returning verbatim source citations when answered.
- **Fail-safe escalation (`needs_human`):** Questions lacking KB support, missing citations, or falling into high-risk categories (such as incident history, contractual SLAs, or certifications) are routed to a human reviewer rather than guessed.

### Planned Next Steps
- Expand to a larger questionnaire set (e.g., CAIQ subset) and hand-grade accuracy, citation rate, and failure modes.
- Document example failure cases, human-review boundaries, and time/cost comparisons against manual responses.