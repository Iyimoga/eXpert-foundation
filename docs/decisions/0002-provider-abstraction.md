# ADR 0002: Keep generation and embeddings provider-independent

- Status: Accepted
- Decision: Define separate interfaces for text generation and embeddings. Configure provider/model server-side.
- Why: Provider access can change; Phase 1 develops through OpenRouter with GPT-4o mini and targets direct OpenAI GPT-4o mini permanently. Embeddings are a separate decision from generation.
- Consequences: Record model identifiers and usage; maintain a provider-neutral evaluation suite; re-embed corpus when embedding model changes.
