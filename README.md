# eXpert - trustworthy website enquiry assistants

eXpert helps organizations create website assistants that answer general enquiries from approved information. A school admissions assistant is the first demonstration, not the product limit: the same foundation supports enquiries for schools, universities, training centres, tech hubs, hospitals' public information, and other organizations.

> eXpert answers from approved evidence, shows sources, and says when it cannot verify an answer.

## Phase 1 goal

Deliver a private staging version of one multi-tenant enquiry assistant. An administrator can add approved public information, test answers, and later embed a small widget on a staging website. Visitors receive grounded answers with citations or a clear abstention.

Phase 1 does not handle student records, patient records, private admissions decisions, medical advice, or autonomous actions.

## Technology and deployment for Phase 1

| Area | Choice | Purpose |
|---|---|---|
| Frontend and widget | Next.js, TypeScript, Tailwind CSS on **Render** | Dashboard and the small embeddable widget bundle. |
| Backend | Python, FastAPI on **Render** | Authentication checks, ingestion, retrieval, chat, quotas, and LLM calls. |
| Database, authentication, storage, vectors | **Supabase** | PostgreSQL, pgvector, Supabase Auth, Storage, and Row Level Security. |
| Development LLM API | **OpenRouter**, using GPT-4o mini | Low-friction development testing through the server-side OpenRouter adapter. |
| Permanent LLM API | **OpenAI GPT-4o mini** | Production model target behind the same provider interface. |

Render hosts the eXpert application components together in Phase 1. Supabase remains a separate managed platform because it supplies the database, authentication, storage, and vector search. Never expose OpenRouter, OpenAI, Supabase secret, or database credentials in the dashboard or widget.

## Current progress

Completed:

- Monorepo folders for API, dashboard, and widget
- API settings validation, safe errors, request IDs, structured logs, and health checks
- Versioned Supabase migration with tenant relationships and RLS policies
- Evidence, ingestion, retrieval, evaluation, and generation contracts
- Deterministic mock provider and server-side OpenRouter adapter
- Initial dashboard shell and widget scaffold
- Automated tests and Ruff checks

Still required before Phase 1 is complete:

- Apply and test the migration in a dedicated Supabase staging project
- Supabase authentication and server-side membership authorization
- Safe source ingestion, chunking, embeddings, and tenant-scoped retrieval
- Public chat API with citations, abstention, quotas, rate limits, and origin checks
- Active widget and dashboard connection to the API
- Render staging deployment and end-to-end evaluation/security checks

## Local setup

### 1. Install prerequisites

- Git
- Python 3.12 or newer
- Node.js LTS and npm
- A Supabase staging project when you reach the database step
- An OpenRouter development key when you reach the controlled live-generation test

### 2. Create local configuration

```powershell
Copy-Item .env.example .env
```

Keep `LLM_PROVIDER=mock` at first. `.env` is private and must never be committed.

### 3. Create the Python environment and install dependencies

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 4. Verify the foundation

```powershell
pytest
ruff check .
uvicorn app.main:app --reload --app-dir apps/api
```

Open these local addresses:

- Health check: `http://127.0.0.1:8000/health`
- API documentation: `http://127.0.0.1:8000/docs`

A `404` at `http://127.0.0.1:8000/` is expected; there is no homepage route.

## Complete Phase 1 in order

### Step 1 - Confirm the OpenRouter development adapter

The adapter is implemented and unit-tested without making a paid request. When a controlled developer-only smoke test is added, update local `.env`:

```env
LLM_PROVIDER=openrouter
LLM_API_KEY=your_openrouter_key
LLM_MODEL=openai/gpt-4o-mini
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MAX_OUTPUT_TOKENS=500
```

Use only GPT-4o mini for this project. Keep the key server-side, cap output tokens, and record usage. Do not place this key in `NEXT_PUBLIC_*`, browser code, screenshots, or GitHub.

### Step 2 - Create Supabase staging

1. Create a new Supabase project named for staging, not production.
2. Put its URL, publishable key, secret key, and database URL in local `.env` or Render's staging secret settings.
3. Review `supabase/migrations/202610200001_initial_tenant_foundation.sql`.
4. Apply it to staging through the Supabase CLI or controlled migration workflow.
5. Verify that Row Level Security is enabled and that unauthenticated browser clients cannot read tenant data.

Never apply a migration to production until the staging migration and rollback approach have been tested.

### Step 3 - Add authentication and authorization

1. Use Supabase Auth for dashboard sign-in.
2. Resolve the signed-in user on every protected API request.
3. Check organization membership and role in the API before every tenant-owned read or write.
4. Treat a public chatbot ID as a locator only, never as authorization.
5. Add tests proving one organization cannot read or modify another organization's data.

### Step 4 - Build safe knowledge ingestion

1. Allow authorized administrators to add approved public pages or documents only.
2. Validate file size, file type, URL, redirects, and downloaded content.
3. Block private, loopback, link-local, reserved, and cloud-metadata network addresses.
4. Store source status, content hash, last checked time, ingestion error, language, and freshness metadata.
5. Split approved text into chunks and retain source links for future citations.

### Step 5 - Add embeddings and retrieval

1. Select one embedding provider, model, and dimension for staging.
2. Record the model and dimension in `embedding_indexes`; never mix vectors with different dimensions.
3. Embed chunks after ingestion and store vectors in pgvector.
4. Retrieve only ready, active chunks belonging to the resolved organization and chatbot.
5. Test relevant retrieval, cross-tenant blocking, stale-source handling, and missing-answer behaviour.

### Step 6 - Build the evidence-backed chat API

1. Create a public chat endpoint that accepts a public chatbot ID, visitor question, and safe conversation identifier.
2. Resolve the chatbot server-side; enforce its status, allowed website origins, quota, and rate limit.
3. Retrieve evidence before generation; abstain when evidence is absent, stale, weak, or conflicting.
4. Call the configured GPT-4o mini provider with bounded evidence and token limits.
5. Validate every returned citation against retrieved source IDs before returning the answer.
6. Store privacy-minimized messages and usage events according to a documented retention policy.

### Step 7 - Connect the dashboard and widget

1. Add authenticated dashboard pages for assistants, sources, test chat, usage, and evaluation status.
2. Show useful empty states and real source status; never fabricate analytics.
3. Replace the widget placeholder with accessible text-only chat UI.
4. Sanitize all rendered content and show citations as safe links.
5. Test the widget on a private staging page before using a public website.

### Step 8 - Evaluate and secure the pilot

1. Expand `evals/school_questions.jsonl` into a reviewable set of at least 100 general-enquiry cases.
2. Include answerable, missing-answer, conflicting-source, stale-source, injection, and cross-tenant cases.
3. Measure retrieval recall, citation validity, groundedness, answer relevance, abstention, latency, and estimated cost.
4. Run authorization, RLS, SSRF, file-validation, rate-limit, and quota tests.
5. Do not launch publicly until the results are reviewed and accepted.

### Step 9 - Deploy to Render staging

1. Create a Render staging environment connected to the GitHub repository.
2. Deploy the FastAPI service and dashboard/widget from the same repository, with separate Render services if their build requirements require it.
3. Add secrets in Render's environment settings; never commit a real `.env` file.
4. Point the API to the Supabase staging project and configure exact staging CORS and chatbot origins.
5. Use a private staging domain, run the full evaluation suite, and review logs without recording secrets or unnecessary visitor content.

## Before a public pilot

- All Phase 1 tests pass in staging.
- A human reviews the evaluation results and representative answers.
- Quotas, rate limits, and output token limits are active.
- RLS and cross-tenant tests pass.
- Backup, restore, retention, deletion, and incident-response procedures are documented.
- The school or organization has approved only public source material.

## Security rules

- Never commit `.env`, `.venv`, `node_modules`, build output, database passwords, or API keys.
- Keep OpenRouter and OpenAI keys on the FastAPI server only.
- Keep Supabase secret keys and `DATABASE_URL` on the server only.
- Do not add student records, patient records, credentials, or private decisions to Phase 1.
- Do not connect Phase 1 to a live public website until staging checks pass.
