# ADR 0002: Keep generation and embeddings provider-independent

- Status: Accepted
- Decision: Define separate interfaces for text generation and embeddings. Configure provider/model server-side.
- Why: Free tiers and model availability change; production may use Gemini or OpenAI. Embeddings are a separate decision from generation.
- Consequences: Record model identifiers and usage; maintain a provider-neutral evaluation suite; re-embed corpus when embedding model changes.
