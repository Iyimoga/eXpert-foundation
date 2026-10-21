# eXpert-foundation
This is eXpert's phase 1.

# eXpert — trustworthy website assistants for organizations

**eXpert** is a multi-tenant SaaS platform for building website assistants that help visitors find reliable information from an organization's published knowledge. The first demo is a school admissions assistant. The product is intended to expand to universities, training centres, tech hubs, and carefully scoped public-information use cases for healthcare organizations.

> Product promise: **answers grounded in sources, honest uncertainty, predictable costs, and measurable quality.**

This repository begins as a modular monolith. Keep the architecture simple until real usage justifies splitting services.

## Product principles

1. **Evidence first.** Retrieve approved source passages before generation. Return citations linked to the original page or document. If the evidence does not answer the question, say that the information could not be verified.
2. **Fresh knowledge.** Record source URLs, hashes, last-checked times, ingestion status, and failures. Re-index changed content and surface stale or conflicting sources.
3. **Affordable by design.** Use provider adapters, token limits, quotas, usage metering, caching where safe, and configurable models. Do not promise unlimited free use.
4. **English first, language-ready.** Keep language selection/configuration explicit; later language support must be evaluated rather than assumed.
5. **Fast setup.** A customer should be able to add a website or documents, inspect imported sources, test the assistant, and embed a small widget.
6. **Measurable quality.** Maintain a versioned evaluation set covering answer correctness, retrieval, citations, and questions that should be declined.
7. **Security by default.** Every tenant-owned record is authorized server-side. Public chatbot IDs are identifiers, not secrets. Provider keys never reach the browser.

## Current phase and scope

### In scope

- Multi-tenant organizations and chatbot configuration
- Public website/PDF knowledge ingestion with safe URL and file validation
- Retrieval-augmented generation (RAG) with source citations and abstention
- Website chat widget and customer dashboard
- Usage metering, plan limits, and evaluation tooling
- Source freshness and ingestion status foundations
- English-only visitor experience, with an extensible language setting

### Explicitly out of scope for the first MVP

- Patient/student personal records or other sensitive data
- Diagnosis, medical advice, or automated decisions affecting eligibility
- WhatsApp, voice, email, or other channels
- Autonomous agents that take actions on behalf of customers
- Custom model training or microservices
- Claims of guaranteed accuracy

## Architecture

```mermaid
flowchart TD
  Visitor[Website visitor] --> Widget[Embeddable TypeScript widget]
  Widget --> API[FastAPI public chat API]
  Dashboard[Next.js customer dashboard] --> API
  API --> Auth[Supabase Auth / server-side authorization]
  API --> PG[(PostgreSQL + pgvector)]
  API --> Storage[Supabase Storage or bounded local dev storage]
  API --> Ingest[Ingestion and freshness service]
  Ingest --> PG
  API --> Retrieve[Retrieval and evidence assembly]
  Retrieve --> PG
  Retrieve --> LLM[Provider adapter: OpenRouter / Groq / Gemini / OpenAI]
  LLM --> Validate[Output and citation validation]
  Validate --> Widget
  API --> Metrics[Usage and evaluation records]
```

### Proposed repository layout

```text
apps/
  api/                 FastAPI backend (auth, ingestion, retrieval, chat, usage)
  dashboard/           Next.js + TypeScript + Tailwind customer dashboard
  widget/              Lightweight embeddable website chat widget
packages/
  shared-types/        Shared API contracts when the widget/dashboard mature
supabase/
  migrations/          SQL schema and row-level security policies
  migrations/          Versioned schema and RLS policies
 docs/
  architecture.md
  security.md
  evaluation.md
  pricing.md
  decisions/            Architecture Decision Records
 evals/
  school_questions.jsonl
```

## Technology choices

- **Dashboard and landing page:** Next.js, TypeScript, Tailwind CSS. Prefer a calm, accessible, human-feeling interface: useful empty states, clear copy, restrained colour, real hierarchy, responsive layouts, and no generic AI-gradient overload.
- **API:** Python 3.12+ and FastAPI. Keep domain logic in services, routes thin, and external providers behind interfaces.
- **Data/auth:** Supabase Auth + PostgreSQL + pgvector. Use migrations. Enforce organization isolation in backend authorization and database policies; never rely on UI filtering alone.
- **Generative model for Phase 1 development:** use OpenAI GPT-4o mini through a server-side provider adapter. Keep the provider interface interchangeable and the deterministic mock available for tests. The OpenAI key must never reach the browser. OpenRouter and Groq remain possible future adapters, but are not the Phase 1 development default.
- **Embeddings:** keep embedding provider/model configurable and record model + dimension with each index. For a zero-cost development workflow, evaluate a local sentence-transformers model; it avoids per-token embedding API fees but uses local compute. Benchmark retrieval quality before selecting production embeddings. Never change embedding dimensions/models without re-embedding the corpus.
- **Tests and quality:** pytest, Ruff, HTTPX/TestClient, Playwright for UI tests later, plus versioned RAG evaluation questions.
- **Version control:** Git and GitHub. Keep `.env` and real customer data out of Git.

## Model API recommendation

Use **OpenAI GPT-4o mini** for Phase 1 development once the live provider adapter is wired. Keep its API key only in the API environment, set token and cost limits, and evaluate it with the school question set before any pilot. The deterministic `mock` provider remains the default for local tests, so no paid key is required to run them. OpenRouter, Groq, Gemini, or other providers can be added later behind the same interface; changing provider must not change the evidence, citation, abstention, or tenant-security rules.

The model must not be the source of truth. The retrieval layer supplies evidence; the model formats an answer based on that evidence; a validation layer checks that citations refer to retrieved source IDs. A model can still make mistakes, so evaluation and abstention are essential.

## Expert system: should eXpert include one?

Yes, but **not as a separate opaque rule engine in the first milestone**. Include a small, explicit policy/rules layer alongside RAG. Examples: do not answer from expired sources; require an authoritative source for fees/deadlines; abstain below a retrieval threshold; never provide medical diagnosis; reject unsafe URL targets; enforce tenant quotas; and escalate conflicting policies for review. These deterministic rules complement generative AI and make behaviour more predictable. A large traditional expert-system shell is unnecessary until a validated domain requires it.

## Getting started

### Prerequisites

- Git
- Python 3.12 or newer
- Node.js LTS and npm
- A Supabase project for shared database/auth testing (local development can begin before connecting one)
- An OpenAI API key for GPT-4o mini development when the live provider adapter is introduced

### Create local environment

```bash
cp .env.example .env
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --app-dir apps/api
```

API health check: `http://127.0.0.1:8000/health`  
API docs during development: `http://127.0.0.1:8000/docs`

The dashboard is an initial Next.js/Tailwind onboarding shell. The widget has a deliberately inert TypeScript mount point until the public chat API, rate limits, origin checks, and consent behavior are implemented.

### Environment variables

Copy `.env.example` to `.env`. Never commit real keys. `LLM_PROVIDER=mock` lets the API run and tests pass without any paid API. Phase 1 will use `LLM_PROVIDER=openai` with `LLM_MODEL=gpt-4o-mini` after the live provider adapter is introduced. Do not put LLM keys in any `NEXT_PUBLIC_*` variable.

## Quality gates before a pilot

- 100-question evaluation set including questions with no answer in the corpus
- Citation validity checks and source-link verification
- Cross-tenant authorization tests
- SSRF tests for private, loopback, link-local, and cloud metadata IPs, including redirects and DNS rebinding considerations
- Upload type/size limits and parser timeouts
- Server-side quotas, rate limiting, bounded retries, and token caps
- Data deletion and retention procedures tested end-to-end
- Backup/restore procedure documented and exercised
- No public launch until security and evaluation checks pass

## Run the foundation locally

These steps run the code that exists today. They do not create a public assistant or connect to a production database.

1. Install Python 3.12 or newer and Node.js LTS.
2. In the repository root, copy `.env.example` to `.env`. Keep `LLM_PROVIDER=mock` for the first run.
3. Create and activate a Python virtual environment.

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

4. Run the checks.

```bash
pytest
ruff check .
```

5. Start the API.

```bash
uvicorn app.main:app --reload --app-dir apps/api
```

6. Open `http://127.0.0.1:8000/health`. This confirms the API process is running. It does not mean that a public website assistant is ready.

## Production-like testing plan

Use a separate **staging** environment before a real website. Never use a production Supabase project, real student records, or a production API key for this phase.

1. Create a dedicated staging Supabase project. Save its URL, publishable key, secret key, and database URL only in the staging API environment.
2. Review and apply the versioned migration in `supabase/migrations/` to staging. Do not apply it to production without approval and a tested rollback plan.
3. Set `APP_ENV=staging`. When the live OpenAI adapter is added, set `LLM_PROVIDER=openai`, `LLM_MODEL=gpt-4o-mini`, and place the API key in the API host's secret manager.
4. Deploy the dashboard, API, and widget to staging domains. Configure CORS and each chatbot's allowed origins to those exact staging domains.
5. Add only approved public demo-school pages or documents. Never upload student data or invent school facts.
6. Run the evaluation set, including missing-answer, conflicting-source, prompt-injection, citation, quota, and cross-tenant tests.
7. Invite a small internal group to test the staging widget on a private staging page. Review weak answers, citations, abstentions, and errors before a public pilot.

### What you can test now

You can run the API health endpoint, unit tests, migration-content tests, dashboard shell, and mock evidence/citation policy locally.

You cannot yet add eXpert to a live website as a working admissions assistant. The current widget is intentionally inactive, there is no public chat route, no database-backed ingestion or retrieval implementation, no live OpenAI adapter, and no staging deployment. Adding the current widget to a website would only show its setup placeholder.

## Deployment decision

A deployment platform has not yet been selected. The technology choices define the application layers rather than tie eXpert to one vendor. This decision must be made before a pilot because it affects secret management, regional data handling, custom domains, logging, rate limiting, cost, and operational support.

For Phase 1, use a simple staging architecture: one managed host for the Next.js dashboard and static widget, one managed container host for FastAPI, and a separate Supabase staging project for authentication, PostgreSQL, pgvector, and storage. Choose providers only after confirming their current pricing, supported regions, environment-secret controls, custom-domain support, and ability to keep the API private behind HTTPS. Keep production separate from staging from the first deployment.

## Pricing philosophy

Prices in `docs/pricing.md` are hypotheses, not final promises. Price in NGN for Nigerian customers and USD for international customers, with usage ceilings and clear overage/upgrade behaviour. Review model cost, hosting, payment fees, tax, support time, and exchange-rate movement before launch. Do not make the free tier unlimited.

## Contributing / workflow

1. Create a feature branch for each change.
2. Add tests for security-sensitive or answer-quality behaviour.
3. Run `pytest` and `ruff check .` before merging.
4. Use migrations for schema changes.
5. Never include real student, patient, or customer records in fixtures.

## Status

This is a **foundation, not a production-ready service**. The repository now has an API configuration/error/logging baseline, an unapplied Supabase schema migration with RLS, provider and pipeline contracts with a deterministic mock, an initial dashboard shell, and a widget mount-point scaffold. Authentication integration, database-backed ingestion/retrieval, public chat authorization/rate limits, real provider adapters, and end-to-end database/RLS tests are still required before real organizations are onboarded.
