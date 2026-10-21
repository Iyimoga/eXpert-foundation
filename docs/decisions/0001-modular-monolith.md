# ADR 0001: Start with a modular monolith

- Status: Accepted
- Decision: One FastAPI backend with clear modules for organizations, knowledge ingestion, retrieval, chat, usage, and evaluation.
- Why: Solo development and zero-budget constraints favour low operational overhead. Module boundaries allow future extraction if load or team size justifies it.
- Consequences: Keep business logic out of route handlers; use provider interfaces; avoid premature microservices.
