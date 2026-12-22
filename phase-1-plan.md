# eXpert Phase 1 implementation plan

## Purpose

Phase 1 creates a trustworthy customer support assistant for a school or training centre, answering general enquiries from approved public information. Small businesses are a later supported segment. The platform is designed for other organizations and integrations through reusable tenant-scoped connectors.

The assistant retrieves approved evidence before answering, shows citations, and abstains when evidence is insufficient. It does not make decisions for an organization or process sensitive records.

## Phase 1 deployment arrangement

| Component | Platform | Responsibility |
|---|---|---|
| Dashboard | Render Static Site if the Next.js app can be exported; otherwise Render Web Service | Host the dashboard on the free plan where available. Confirm the build output before choosing the service type. |
| API | Render Free Web Service | Run FastAPI with mock AI by default. Free instances sleep after inactivity and take time to wake. |
| Database | Supabase Free PostgreSQL | Host application data in the eXpert Development DB project. Confirm compatibility with the existing PostgreSQL schema before initialization. |
| Identity | Microsoft Entra External ID | OAuth 2.0 / OIDC access tokens; API validates tokens and separately resolves organization membership. |
| Development AI | Deterministic mock | Keeps routine development and evaluation free; use a live provider only for intentional quality checks. |
| Live AI | OpenAI GPT-6 Luna | Planned after mock development. API usage is billed separately; evaluate answer quality and confirm the budget before enabling. |
| Handoff email | HTTPS email API adapter | Optional and disabled by default; configure a provider and budget before enabling. |

Render and Supabase are the development hosting targets. The Render API is deployed at https://expert-api-flyb.onrender.com and the Supabase development project is healthy in West EU (Ireland). The API health and readiness pages were reported OK. Application tables have not yet been initialized.

Keep mock AI as the default. After development with mock AI, evaluate GPT-6 Luna as the live model. Its API is usage based. Use live requests only after confirming the budget and current rates. Render free web services can sleep and share monthly instance hours. Supabase free projects have storage limits and may pause when inactive. Live AI and email providers can incur separate costs. This arrangement is for development and staging.

## Scope

Conversation follow-ups should work across the website widget and clients of the
answer API. The API accepts an optional previous turn and returns the resolved
question. Mobile apps and future platform integrations can pass that context
when they have a conversation. Nestuge remains a source connector and can
provide approved product and public hub content to the same answer pipeline.
Source ingestion and answer quality should be evaluated across schools,
training centres, businesses and other supported platforms.

The pilot supports English general support enquiries from approved public pages and documents. It includes organization isolation, source status, evidence-backed answers, citations, abstention, usage metering, evaluation, and email notification on human handoff.

It excludes private student data, student-specific inquiries, medical advice, admissions or eligibility decisions, autonomous actions, social media pages, and unlimited usage. Nestuge is a later read-only connector, limited to approved product and public hub content; no customer, transaction, membership-only, or write access.

## Completion path

1. Implement and verify local request contracts, deterministic mock AI, and configuration defaults.
2. Create the Supabase development database and establish a compatible application schema. The existing Azure migrations remain pending review for platform compatibility. Confirm tables and application data ownership before hosted use.
3. Configure Entra External ID sign-in, organization membership roles, and API-side authorization before any tenant data endpoint.
4. Build safe source ingestion, chunking, embeddings, tenant-scoped retrieval, and freshness tracking.
5. Add an authenticated dashboard and a public chat endpoint only after secure assistant lookup, origin checks, quotas, evidence thresholds, citation validation, and abstention exist.
6. Add handoff records and email delivery through a configurable HTTPS provider; keep the feature disabled without valid configuration.
7. Connect the dashboard and replace the widget placeholder with accessible chat UI.
8. Add a reusable connector framework, then implement Nestuge read-only sync for products and public hub content only.
9. Evaluate at least 100 cases, including missing answers, conflicts, stale sources, prompt injection, visibility restrictions, tenant boundaries, email handoff, latency, and cost.
10. Use free development hosting only for development/staging; complete security, backup, reliability, and quality review before any public pilot.

## Non-negotiable rules

- Mock AI is the default. No live AI provider is selected until costs and quality are reviewed.
- Provider keys and database URLs stay server-side.
- A public chatbot ID is not authorization.
- PostgreSQL RLS supports, but does not replace, backend authorization.
- A response without sufficient approved evidence must abstain.
- Nestuge access is read-only and limited to approved products and public hub content.
- Never ingest members-only content, customer/member records, or transaction data in the first connector.
- Handoff email must not include unnecessary conversation content or sensitive information.

## Current progress

Status for the local prototype as of 2026-12-17:

| Roadmap item | Status |
|---|---|
| Local contracts, mock AI, and configuration defaults | Complete for the local prototype. |
| Hosted PostgreSQL | Supabase Free project created and healthy. Application migrations and hosted verification remain pending. Local PostgreSQL remains available. |
| Render API | Free web service deployed; health and readiness reported OK. Full application operation remains unverified. |
| Render dashboard | Deployment pending. |
| Entra sign-in and organization membership | API token validation and route guards exist. Dashboard MSAL sign-in is implemented; tenant app registration, configuration values, and linking existing development membership remain pending. |
| Safe source ingestion and tenant-scoped retrieval | Public website ingestion, full-text retrieval, and manual source refresh are implemented locally. Embedding-based retrieval and scheduled freshness checks remain future work. |
| Dashboard and public widget | Local dashboard and origin-scoped widget are implemented. Production identity configuration is still required before hosted use. |
| Human handoff | Not implemented. A disabled email adapter exists; an opt-in request flow and handoff records are still needed. |
| Connector framework and Nestuge read-only sync | Not started. |
| Evaluation and hosted pilot readiness | Not complete; hosted application verification, evaluation and security review remain pending. |

The next work is to prepare the application schema for Supabase, then confirm the Render API can use it. Dashboard hosting and the existing identity integration remain separate work. Complete the remaining review before a public pilot.
