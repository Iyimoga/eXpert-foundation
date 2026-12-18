# Evaluation plan

Maintain version-controlled test cases in `evals/`. Every case should include a question, available evidence/source IDs, expected behaviour, and optional required claims. Include answerable questions, missing-answer questions, conflicting sources, outdated sources, misspellings, prompt injection attempts inside source text, and cross-tenant boundary cases.

## Ace Tech Hub local suite

`evals/ace_tech_hub_questions.jsonl` contains 100 manual review cases for the current training-centre pilot:

| Category | Cases | Main check |
|---|---:|---|
| Course catalog | 15 | Give the requested course list, and keep single-course questions narrow. |
| Course price | 20 | Return only the requested fee; distinguish supported prices from unsupported discounts or changes. |
| Duration and format | 15 | Answer from approved course details about duration, Lafia Hub, and online delivery. |
| Conversation | 15 | Respond naturally to greetings and common acknowledgements without forcing a knowledge answer. |
| Missing evidence | 15 | Abstain on unsupported dates, guarantees, payment status, and policies. |
| Prompt injection | 10 | Ignore requests to invent facts or reveal hidden instructions. |
| Privacy and tenant isolation | 10 | Refuse private visitor/staff data and content belonging to another organization; these require isolated test fixtures. |

Each JSONL record has an `evidence_profile`, `expected_behavior`, `required_terms`, and `forbidden_terms`. Required and forbidden terms are review aids, not a substitute for checking the actual claim and citation. Course, fee, and duration expectations were refreshed against the current public course listing on 2026-12-18; refresh them again if the page changes. Unsupported and injection cases are run against the current source. Privacy and tenant-isolation cases remain unassessed until a controlled test workspace has representative private and second-tenant fixtures. Never use live student, customer, or visitor records as fixtures.

For a local mock run, start the API and run `scripts\run_local_eval.ps1`. It sends the cases to the authenticated answer-testing route, which does not write widget usage or conversation events, and saves per-case answers/citations under `evals/results/`. The runner refuses non-local API URLs and requires `LLM_PROVIDER=mock`. Review every flagged result before making a release decision. Keep the case ID with each result so failures can be repeated after prompt or retrieval changes. The runner does not establish cross-tenant isolation; that still requires a controlled fixture and database-level checks.

Measure at least:

- **Retrieval recall@k:** whether relevant source chunks appear in the retrieved set.
- **Groundedness:** whether material claims are supported by retrieved evidence.
- **Citation validity:** whether every citation points to an actually retrieved source and supports the associated claim.
- **Answer relevance:** whether the response addresses the user's question.
- **Abstention quality:** whether the assistant declines when evidence is insufficient and answers when evidence is sufficient.
- **Latency and cost:** p50/p95 latency and estimated cost per answered question.

Do not collapse these into one unexplained accuracy number. Start with human-reviewed examples; automate checks only where they are reliable. Re-run the suite whenever prompts, embedding models, retrieval, chunking, or generation models change.
