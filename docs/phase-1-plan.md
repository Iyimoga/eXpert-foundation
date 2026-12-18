# eXpert Phase 1 implementation plan

## Purpose

Phase 1 creates a trustworthy customer support assistant for a school or training centre, answering general enquiries from approved public information. Small businesses are a later supported segment. The platform is designed for other organizations and integrations through reusable tenant-scoped connectors.

The assistant retrieves approved evidence before answering, shows citations, and abstains when evidence is insufficient. It does not make decisions for an organization or process sensitive records.

## Phase 1 deployment arrangement

| Component | Platform | Responsibility |
|---|---|---|
| Dashboard | Azure Static Web Apps Free | Host the current static Next.js export; move to a container host if server rendering is introduced. |
| API | Azure Container Apps Consumption | Run FastAPI with mock AI by default and scale to zero; cold starts are expected. |
| Database | Azure Database for PostgreSQL Flexible Server Free tier, when eligible | Managed PostgreSQL with pgvector and RLS; explicitly select the offer in the portal and verify account/region eligibility. |
| Identity | Microsoft Entra External ID | OAuth 2.0 / OIDC access tokens; API validates tokens and separately resolves organization membership. |
| Development AI | Deterministic mock | Keeps routine development and evaluation free; use a live provider only for intentional quality checks. |
| Live AI | Direct OpenAI API through provider adapter | Optional and disabled by default; OpenAI billing is separate from Azure. |
| Handoff email | HTTPS email API adapter | Optional and disabled by default; configure a provider and budget before enabling. |

Azure is the deployment target. Keep mock AI as the default and confirm Azure's actual free grants, PostgreSQL eligibility, region availability, and billing alerts before deploying. This is a development baseline, not a production readiness claim. PostgreSQL free-tier selection is a separate portal step.

## Scope

The pilot supports English general support enquiries from approved public pages and documents. It includes organization isolation, source status, evidence-backed answers, citations, abstention, usage metering, evaluation, and email notification on human handoff.

It excludes private student data, student-specific inquiries, medical advice, admissions or eligibility decisions, autonomous actions, social media pages, and unlimited usage. Nestuge is a later read-only connector, limited to approved product and public hub content; no customer, transaction, membership-only, or write access.

## Completion path

1. Implement and verify local request contracts, deterministic mock AI, and configuration defaults.
2. Create an eligible Azure PostgreSQL development server, enable pgvector, apply the Azure migrations, and verify RLS and data ownership.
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

Status for the local prototype as of 2026-12-18:

| Roadmap item | Status |
|---|---|
| Local contracts, mock AI, and configuration defaults | Complete for the local prototype. |
| Azure PostgreSQL development server and RLS verification | Local PostgreSQL is in use; Azure provisioning and hosted RLS verification remain pending. |
| Entra sign-in and organization membership | API token validation and route guards exist. Dashboard MSAL sign-in is implemented; tenant app registration, configuration values, and linking existing development membership remain pending. |
| Safe source ingestion and tenant-scoped retrieval | Public website ingestion, full-text retrieval, manual refresh and a local freshness watcher are implemented. Hosted scheduling and embedding-based retrieval remain future work. |
| Dashboard and public widget | Local dashboard and origin-scoped widget are implemented. Production identity configuration is still required before hosted use. |
| Human handoff | Opt-in widget request, manager view, and delivery records are implemented locally. Apply the handoff migration and configure Resend plus an organization support email to enable delivery. |
| Connector framework and Nestuge read-only sync | Reusable framework local functionality tests passed for sample content, empty catalogs, and source failures. Nestuge API adapter, connection setup, persistence, and sync remain pending until scoped API access is available. |
| Evaluation and hosted pilot readiness | The local answer-quality run passed 80 of 80 automated checks after improvements and expectation corrections. See `docs/answer-quality-review-20261218.md`. Hosted pilot readiness remains pending. |

The sample answer and citation review and local latency summary are recorded in `docs/answer-quality-sample-review-20261218.md`. The local freshness watcher and refresh workflow were tested, and the post-refresh answer-quality run passed 80 of 80 checks. Hosted scheduling remains pending. Nestuge's read-only API adapter and connection/sync persistence await scoped credentials and API access. Entra registration and live email delivery are deferred until the required accounts and settings are available.

Hosted pilot preparation now includes a local smoke rehearsal and an operations checklist in `docs/hosted-pilot-readiness.md`. Hosting remains on hold pending account, budget and configuration decisions.
