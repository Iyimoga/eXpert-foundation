# Architecture and request lifecycle

## Answer lifecycle

1. Validate request shape, origin, chatbot status, tenant quotas, and rate limit.
2. Resolve the chatbot's tenant from server-side records; never accept a tenant ID as authorization proof.
3. Retrieve only chunks belonging to that chatbot/tenant and active sources.
4. Apply deterministic policy checks: stale sources, critical facts, conflicting evidence, and minimum retrieval confidence.
5. If evidence is insufficient, return an abstention with a helpful next step.
6. Otherwise call the configured LLM adapter with bounded evidence and instructions to answer only from evidence.
7. Validate cited source IDs against the retrieved set. Do not display invented citations.
8. Return answer, citations, abstention metadata, and request ID; meter tokens/cost where provider data is available.
9. Record privacy-minimized quality and usage events according to retention policy.

## Expert-system / rules layer

Implement small deterministic policies in code first. Rules should be named, tested, versioned, and explainable. Do not let the LLM override tenant permissions, safety policies, source status, quotas, or authorization. A larger rule engine can be evaluated later if a validated domain needs complex, auditable decision tables.

## Tenant isolation

Every tenant-owned table carries an organization identifier or is reachable only through a tenant-scoped parent. All protected API requests must authenticate the user and verify organization membership and role. Database Row Level Security (RLS) is a second barrier, not a substitute for backend authorization. Use composite foreign keys or equivalent constraints to prevent cross-tenant relationships. Service-role keys are server-only.

## Source freshness

Store canonical URL, last checked time, HTTP status, content hash, last successful ingestion, and last error. A scheduled job can re-check approved public pages. Follow redirects carefully, resolve DNS at connection time, and block loopback, private, link-local, multicast, reserved, and cloud metadata addresses on every hop. Set page, byte, timeout, redirect, and total-crawl limits. Re-check DNS to reduce rebinding risk. Do not crawl URLs supplied by a visitor; only authorized administrators may add sources.

## Retrieval and embeddings

Store embedding model identifier and dimensions with the index configuration. Query vectors and corpus vectors must use the same model/version. Start with a baseline retrieval approach and compare top-k relevance on the evaluation set. Re-embedding is required when the embedding model or dimensions change.

## Language expansion

Keep `language` and locale metadata explicit in chatbot settings, source records, and evaluation cases. English is the only enabled product language initially. Do not claim multilingual accuracy until each language is tested with real examples.
