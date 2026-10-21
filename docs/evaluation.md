# Evaluation plan

Maintain version-controlled test cases in `evals/`. Every case should include a question, available evidence/source IDs, expected behaviour, and optional required claims. Include answerable questions, missing-answer questions, conflicting sources, outdated sources, misspellings, prompt injection attempts inside source text, and cross-tenant boundary cases.

Measure at least:

- **Retrieval recall@k:** whether relevant source chunks appear in the retrieved set.
- **Groundedness:** whether material claims are supported by retrieved evidence.
- **Citation validity:** whether every citation points to an actually retrieved source and supports the associated claim.
- **Answer relevance:** whether the response addresses the user's question.
- **Abstention quality:** whether the assistant declines when evidence is insufficient and answers when evidence is sufficient.
- **Latency and cost:** p50/p95 latency and estimated cost per answered question.

Do not collapse these into one unexplained accuracy number. Start with human-reviewed examples; automate checks only where they are reliable. Re-run the suite whenever prompts, embedding models, retrieval, chunking, or generation models change.
