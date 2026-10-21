# eXpert Phase 1 implementation plan

## Purpose

Phase 1 creates a trustworthy assistant for general website enquiries. School admissions is the first example, but the platform is designed for any organization that wants answers grounded in approved public information.

The assistant retrieves approved evidence before answering, shows citations, and abstains when evidence is insufficient. It does not make decisions for an organization or process sensitive records.

## Phase 1 deployment arrangement

| Component | Platform | Responsibility |
|---|---|---|
| Dashboard and widget | Render | Host the Next.js dashboard and distribute the small embeddable widget. |
| API | Render | Run the FastAPI service, server-side authorization, ingestion, retrieval, chat, quotas, and provider calls. |
| Database, auth, storage, vectors | Supabase | Managed PostgreSQL, pgvector, Supabase Auth, Storage, and Row Level Security. |
| Development LLM | OpenRouter with GPT-4o mini | Development-only routed model access; key stays in FastAPI configuration. |
| Permanent LLM | OpenAI GPT-4o mini | Production model target through an interchangeable server-side provider adapter. |

Render hosts the eXpert application in this phase. Supabase is a required managed dependency, not a second eXpert application host.

## Scope

The pilot supports English general enquiries from approved public pages and documents. It includes organization isolation, source status, evidence-backed answers, citations, abstention, usage metering, and evaluation.

It excludes private student/patient data, medical advice, admission or eligibility decisions, autonomous actions, and unlimited usage.

## Completion path

1. Verify the foundation and OpenRouter adapter locally using the mock provider and automated tests.
2. Create a separate Supabase staging project and apply the versioned migration.
3. Implement Supabase sign-in, membership roles, and API-side authorization.
4. Build safe ingestion, chunking, configurable embeddings, and tenant-scoped retrieval.
5. Build the public chat endpoint with origin checks, quotas, evidence thresholds, citation validation, and abstention.
6. Connect the dashboard and replace the widget placeholder with accessible chat UI.
7. Evaluate at least 100 cases, including missing answers, conflicts, stale sources, prompt injection, and tenant boundaries.
8. Deploy to Render staging, use only approved public information, and complete security and quality review before a public pilot.

## Non-negotiable rules

- GPT-4o mini is the only Phase 1 LLM target; do not add Gemini or Groq.
- Provider keys, database URLs, and Supabase secret keys stay server-side.
- A public chatbot ID is not authorization.
- RLS supports, but does not replace, backend authorization.
- A response without sufficient approved evidence must abstain.
