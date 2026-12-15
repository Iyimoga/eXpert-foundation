# ADR 0002: Keep generation and embeddings provider-independent

- Status: Accepted
- Decision: Define separate interfaces for text generation and embeddings. Configure provider/model server-side.
- Why: Provider access can change. Azure deployment uses direct OpenAI for controlled live checks and deterministic mock mode for routine development. Embeddings remain a separate decision from generation.
- Consequences: Record model identifiers and usage; maintain a provider-neutral evaluation suite; re-embed corpus when embedding model changes.
