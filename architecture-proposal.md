# eXpert System Architecture Proposal

**Status:** Founder direction confirmed; implementation baseline  
**Date:** 15 December 2026  
**Scope:** Implementation baseline for the agreed pilot; detailed production and provider decisions remain subject to validation.

## Product direction

eXpert is a multi-tenant **customer support assistant** for organizations that need to answer recurring questions accurately from information they approve. The first pilot targets a school or training centre, with organization email notifications for escalations. Small businesses remain a supported next segment. The product serves website visitors first, offers an API for existing mobile applications, and is designed to connect to platforms such as Nestuge and other customer systems through replaceable, permission-scoped connectors.

The assistant answers from approved evidence, cites sources where the channel permits, abstains when it cannot verify an answer, and offers a human handoff. The initial scope is general/public support: no admissions decisions, student records, health advice, payments, or autonomous consequential actions.

## Recommended architecture

```mermaid
flowchart LR
    W[Website widget] --> G[Channel and API gateway]
    M[Existing mobile app / API] --> G
    N[Nestuge connector] --> P[Approved knowledge sync]
    X[Other platform connectors] --> P
    G --> I[Identity, tenant and policy layer]
    I --> O[Conversation orchestrator]
    O --> R[Evidence retrieval]
    R --> D[(PostgreSQL + pgvector)]
    O --> L[LLM provider adapter]
    O --> H[Handoff inbox and email notification]
    O --> U[Usage, quotas and audit]
    A[Admin dashboard] --> G
    S[Approved sites and files] --> P
    P --> D
    P --> F[(Object storage)]
```

## Main components

1. **Organization dashboard:** Guided setup for organization profile, support assistant, approved sources, test questions, escalation contact, integrations, and usage. Keep safe defaults and explain setup in plain language.
2. **Website widget:** Small, accessible, mobile-friendly embed. It calls the public assistant endpoint using an assistant locator, never a secret. The backend enforces origin rules, quota, and rate limit.
3. **Versioned API:** A stable server-side API allows a customer’s existing mobile application or another frontend to use the same assistant. A native eXpert mobile app is not part of the pilot; build one only if pilot evidence supports it.
4. **Connector framework:** Each platform connector translates its API/auth/webhooks into eXpert’s normalized source or conversation contracts. Store each customer’s credentials encrypted and tenant-scoped. Record granted scopes, health, sync status, last successful sync, and revocation. Do not let a connector’s token or platform identifier establish eXpert tenant authorization.
5. **Initial Nestuge connector:** Read only approved product details and public hub content. Exclude customer lists, membership-only content, transactions, and all write scopes. Prefer the Nestuge REST API with the narrowest read scopes; keep its MCP endpoint as a later option because the documented MCP path requires Plus and exposes a broader tool surface. Re-check visibility and freshness during sync, and retain source URLs/IDs for citations.
6. **Email handoff:** When evidence is weak, the visitor asks for a person, or the request is out of scope, create a handoff record and notify the organization’s configured support email. Email should contain a concise summary and secure dashboard link, not unnecessary sensitive conversation content. Use a delivery provider/adapter rather than hard-coding SMTP; queue, retry, deduplicate, and record delivery status.
7. **Identity and tenant policy:** Resolve organization and assistant from trusted server-side state. Check membership, role, channel binding, allowed operations, quotas, and rate limits before accessing knowledge or calling a model.
8. **Conversation orchestrator:** A single deterministic workflow manages context, retrieval, prompt assembly, provider calls, citation validation, abstention, email handoff, and channel-specific response formatting. Models cannot choose the tenant, change permissions, or create new tools.
9. **Knowledge pipeline:** Admins approve public URLs, documents, text, and synced connector records. Validate and parse safely, preserve provenance and freshness, chunk consistently, and embed using a recorded model/dimension. Retrieval filters by authorized tenant, assistant, source status, visibility, and freshness before ranking results.
10. **Provider interfaces:** Keep generation and embeddings behind separate interfaces. Begin with one inexpensive model and one embedding configuration. Bound context, retrieval size, output tokens, timeout, retries, and concurrency. Record model version and usage; change providers only with evaluation.
11. **Usage and observability:** Enforce hard caps by organization, assistant, channel, and model use. Track token estimates, requests, latency, error rates, queue depth, and handoff delivery. Avoid routine retention of full prompts and visitor messages.

## Tenant isolation and data model

Retain the shared PostgreSQL + pgvector direction for the initial product. Every tenant-owned item must be associated with its organization: members/roles, assistants, sources, chunks, embeddings, platform connections and credentials, conversations, messages, handoffs, email deliveries, jobs, usage, evaluations, and generated results.

Use server-derived tenant context, database constraints, and row-level security as defense in depth. Public assistant IDs and third-party IDs are locators only. Apply tenant and assistant filters before retrieval results can reach the model. Scope storage paths, cache keys, webhook deduplication keys, job payloads, and logs to the tenant. Keep connector secrets server-side and rotate/revoke them. Do not put student records, credentials, or other sensitive data into the first pilot.

Start with pooled infrastructure. Offer database, index, model, or deployment isolation selectively only when a customer contract, compliance or residency requirement, or measured workload justifies the expense and operations.

## Integration strategy for platforms beyond Nestuge

Nestuge is the first named platform, but the product should not be structurally tied to it. Define connector capabilities around common operations such as:

- `discover_sources` and `sync_public_content`
- `verify_connection` and `refresh_connection`
- `receive_event` for verified webhooks
- `map_external_identity` only when a future customer-approved workflow needs it
- `request_handoff` or `create_ticket` only with an explicit scope and approval policy

Each connector declares supported capabilities and permissions. Unsupported capabilities stay unavailable. Integration setup should show what data eXpert will read, which source visibility is accepted, when it last synced, and how to disconnect it. Add future platforms based on pilot demand and documented APIs, not by granting broad agent access preemptively.

## Release sequence

### Pilot foundation

- One school/training-centre customer profile and a guided assistant setup.
- Website widget, public information sources, citations, abstention, and an answer-testing screen.
- Organization email notification plus handoff record when a human is needed.
- Usage caps and basic metrics from the first live request.

### First connector

- Nestuge read-only product and public hub content sync behind the connector interface.
- Explicit content visibility checks and per-source sync freshness.

### Expand after pilot evidence

- Connect other platforms through the same connector contracts where customer demand exists.
- Add a dashboard inbox/assignment workflow, richer email templates, additional channels, or a mobile SDK according to pilot feedback.
- WhatsApp Business remains optional and is not required for the product or the current scope.

## Azure hosting and development cost decision

Azure is the deployment target. The baseline uses Azure Container Apps Consumption for FastAPI, Azure Static Web Apps Free for the static Next.js dashboard, Azure Database for PostgreSQL Flexible Server where its free offer is available, and Microsoft Entra External ID for OAuth 2.0 / OIDC. PostgreSQL free-tier selection remains a portal step so eligibility, region, and the actual offer can be checked before creating the server. Bicep provisions application hosting resources, not a potentially billable database.

This is a low-cost development path, not a promise of zero cost or production readiness. Azure's free account credit is time-limited; Container Apps has usage grants; PostgreSQL availability and free tier depend on subscription and region. Log Analytics ingestion, OpenAI requests, and email delivery can be billed separately. Keep mock AI enabled for ordinary development, set budget alerts, and inspect the deployment what-if and pricing before provisioning. The API scales to zero and may have a cold start. If Next.js server rendering or server routes are added, reassess dashboard hosting and cost.

The Entra JWT helper, database schema, and infrastructure are scaffolding. Tenant authentication, repository-level RLS context, and dashboard sign-in still need implementation before any pilot.

## Cost and performance principles

- Default to one shared deployment, one relational database, and one model configuration.
- Use local mock responses for most development and tests; reserve live model calls for targeted quality checks.
- Ingest and re-embed asynchronously; keep visitor chat path short and bounded.
- Limit retrieved chunks, input/output tokens, request size, retries, and concurrent requests.
- Set hard tenant quotas and show usage before limits are reached; alert on platform usage as well as model costs.
- Cache only where keys include tenant, assistant, source versions, and relevant policy. Avoid semantic response caching for private or changing content until safe invalidation and partitioning are in place.
- Use indexes and query measurements before adding a queue, search service, microservices, or dedicated tenant infrastructure.
- Make the widget lightweight, defer nonessential dashboard code, and avoid re-fetching static content on each answer.

## Reliability, security, and quality requirements

- Verify webhook signatures over raw bodies, deduplicate provider retries, respond quickly, and enqueue longer work.
- Validate URL redirects and destination IPs; apply byte, page, parser, and time limits to ingestion.
- Apply organization/assistant/channel rate limits and monthly hard caps.
- Define retention, deletion, export, backup, and restore expectations before onboarding real users.
- Evaluate answerable/unanswerable questions, stale/conflicting sources, prompt injection, visibility rules, citations, latency, cost, email handoff, and cross-tenant isolation.
- Escalate low-evidence, unsupported, or out-of-scope questions to the organization. Email notification is a delivery mechanism, not a guarantee of immediate human response; show the visitor an appropriate expectation.

## Confirmed implementation decisions

| Decision | Recommendation |
|---|---|
| Product positioning | Customer support assistant |
| First pilot | One school or training centre; public/general support enquiries |
| Later customer segment | Small businesses |
| First channel | Website widget; versioned API for existing mobile apps |
| First platform connector | Nestuge, read-only for products and public hub content |
| Other platforms | Design a connector framework; add platforms based on demand and public/supported APIs |
| Human escalation | Handoff record plus organization email notification |
| Email delivery | HTTPS email provider adapter; disabled until configured |
| Agent actions | None in the initial pilot; no write scopes or consequential automation |
| Hosting for development | Azure Container Apps, Static Web Apps, and eligible PostgreSQL free offer; verify quotas and costs before provisioning |
| Identity | Entra External ID OAuth 2.0 / OIDC; validate API access tokens and separately authorize organization membership |
| AI | Mock by default; one low-cost provider/model for controlled live tests |
| Scale model | Shared modular monolith first; scale components or isolate tenants only when observed needs justify it |

## Founder decisions recorded

- Product positioning is broadened to **customer support assistant**.
- The first pilot is a **school/training centre**.
- Human handoff should notify the organization by email.
- No Azure subscription or Microsoft for Startups application is currently in progress; do not assume credits.
- Use Azure for deployment and prioritize free usage during development; verify subscription, free-tier eligibility, region, and costs before provisioning.
- Nestuge’s first workflow is limited to answers about products and public hub content.
- Other platforms must be considered through a reusable integration design.
- Social media pages are out of scope.

## Reference interpretation and limits

The supplied Neomeric and pasted architecture articles, project architecture/security documents, and multi-tenant papers consistently support carrying trusted tenant identity through retrieval, files, jobs, caches, tools, outputs, and usage; using pooled infrastructure early; and adding dedicated isolation only for justified needs. Agentic references support governance and human oversight, so eXpert starts with deterministic evidence-based answers rather than autonomous agents. Research performance figures are hypotheses, not eXpert guarantees.

The Nestuge docs support a narrow REST integration: scoped API keys include `products:read`; product APIs expose product descriptions and public-facing metadata; hub endpoints expose content with visibility fields; members-only content must be excluded. Nestuge MCP requires Plus, so the low-cost first connector should use the narrow-scoped REST API. The connector should sync only approved, public content and should avoid customer/transaction endpoints.

Some supplied PDFs could not be fully text-extracted in this workspace. Their filenames and available abstracts/searchable metadata informed themes where identifiable, but this proposal does not claim a full-page review of every paper.



