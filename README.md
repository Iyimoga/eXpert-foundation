# eXpert - customer support assistants grounded in approved information

eXpert helps organizations answer recurring customer questions from information they approve. The first pilot is a school or training centre. Later customers may include small businesses and platform sellers such as Nestuge users. eXpert cites its sources, abstains when evidence is weak, and can route a question to a person.

The pilot handles public/general support only. It does not process student records, make admissions decisions, expose member-only content, or perform consequential actions.

## Architecture baseline

| Area | Choice | Notes |
|---|---|---|
| Dashboard/widget | Next.js static export on Azure Static Web Apps Free | Current dashboard has no server routes. Move to a container host if SSR is introduced. |
| API | FastAPI container on Azure Container Apps Consumption | Scale-to-zero, bounded to one replica for the development deployment. |
| Data | Azure Database for PostgreSQL Flexible Server + pgvector + RLS | Create through the Azure portal with its Free tier selected. Use a separate non-owner runtime role. |
| Identity | Microsoft Entra External ID using OAuth 2.0 / OpenID Connect | API validates access-token signature, issuer, audience, expiry, and subject. Organization membership is checked separately. |
| Generation | OpenAI API behind the server-side provider adapter | Mock mode remains default. OpenAI usage is billed separately from Azure. |
| Workflow/RAG libraries | Plain Python service modules initially | LangGraph and LlamaIndex remain options; add them when durable workflows or specialized ingestion justify their added complexity. |
| External platforms | Tenant-scoped connector framework | Nestuge starts read-only for products and public hub content. Other platforms use the same connector boundary. |

`deployment/azure/main.bicep` provisions the API, Container Apps environment, Log Analytics workspace, and Static Web App. PostgreSQL creation is a separate portal step because the free-trial offer must be explicitly selected and is account/region dependent. The deployment also needs a GitHub Container Registry read token and Entra OpenID configuration values.

## Cost and free-tier notes

Azure is the hosting target, but this is not a guarantee that all usage remains free. The Azure account currently offers a $200 credit for 30 days; Azure Container Apps and some database usage also have defined free allowances. Limits, region eligibility, and signup offers vary. OpenAI requests and email delivery can create separate bills. Check Cost Management before deployment and keep mock AI enabled for ordinary development.

The Container Apps environment includes Log Analytics. Its ingestion beyond the included allowance can be billed. PostgreSQL free eligibility must be selected in the portal; free usage has service, region, storage, and time limits. This scaffold uses a consumption API with zero minimum replicas and one maximum replica, so first requests can be delayed by a cold start.

Do not deploy until subscription free grants, resource region, and expected charges have been reviewed. Do not switch the Azure free account to pay-as-you-go if the goal is to avoid charges after the free period.

## Local development

Prerequisites: Git, Python 3.12+, Node.js LTS with npm, and Docker Desktop for the local PostgreSQL/pgvector service. Azure CLI/Bicep are needed only when preparing a deployment.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
docker compose up -d postgres
python scripts/setup_local_database.py
```

The local database uses pgvector and a restricted `expert_app` role. `.env.example` includes local-only database credentials and a development identity for trying workspace creation. `DEV_AUTH_SUBJECT` is rejected unless `APP_ENV=development`; never set it in Azure or production.

### Dashboard sign-in

The dashboard uses Microsoft Authentication Library (MSAL) with the authorization code flow and PKCE. Leave the frontend Entra values blank for local development; the API then uses `DEV_AUTH_SUBJECT`. To use real sign-in, register the dashboard as a **single-page application**, configure its exact redirect URL, expose an API access scope, and grant the dashboard permission to request that scope. Microsoft documents this SPA flow through MSAL and PKCE. ([Microsoft Entra SPA sign-in](https://learn.microsoft.com/en-us/entra/identity-platform/scenario-spa-sign-in), [MSAL Browser initialization](https://learn.microsoft.com/en-us/entra/msal/javascript/browser/initialization))

Copy `apps/dashboard/.env.example` to `apps/dashboard/.env.local` and set:

- `NEXT_PUBLIC_ENTRA_CLIENT_ID`: the dashboard SPA application's client ID.
- `NEXT_PUBLIC_ENTRA_AUTHORITY`: the authority URL for the External ID tenant.
- `NEXT_PUBLIC_ENTRA_API_SCOPE`: the API scope, such as `api://<api-app-client-id>/access_as_user`.
- `NEXT_PUBLIC_API_BASE_URL`: the API's reachable base URL.

In the root `.env`, set `OIDC_ISSUER`, `OIDC_AUDIENCE`, and `OIDC_JWKS_URL` to the matching API access-token values from the tenant's OpenID configuration. Keep `DEV_AUTH_SUBJECT` limited to local development. Frontend values are public identifiers; do not put client secrets in the dashboard. For an existing workspace created with `DEV_AUTH_SUBJECT`, the signed-in Entra user's `sub` must be linked to its membership before that user can see it.

The dashboard validates configuration and requires sign-in outside development. Protected dashboard requests acquire an API access token silently and send it as a bearer token. Local development continues to work without an Entra tenant.

### Human follow-up

The dashboard can store an organization's support email. When the assistant abstains, a visitor may explicitly choose to send that question to the team; the widget tells them what will be shared and asks them not to include sensitive or personal records. Requests are saved with delivery status for managers. The widget offers this when a support email is saved and the API provider is configured. Use `SUPPORT_EMAIL_PROVIDER=mock` only in development to record a simulated handoff without sending email; use `resend` with `SUPPORT_EMAIL_API_KEY` and `SUPPORT_EMAIL_FROM` for real email delivery. Apply the migrations with `python scripts/setup_local_database.py` after updating the API package.

After pulling a new application change, update the local Python package and apply any new migrations with:

```powershell
pip install -e ".[dev]"
python scripts/setup_local_database.py
```

The first source workflow accepts one public HTTPS page at a time, stores its extracted text in tenant-scoped PostgreSQL chunks, and uses PostgreSQL full-text search without paid embeddings. It rejects private/local destinations, rechecks DNS at connection time, limits redirects, and caps page size. Text retrieval is prepared; answer generation from those sources is the next feature.

In terminal 1, start the API from the project root:

```powershell
uvicorn app.main:app --reload --app-dir apps/api
```

In terminal 2, start the dashboard:

```powershell
Set-Location C:\Users\HomePC\Desktop\eXpert\apps\dashboard
npm run dev
```

Open `http://localhost:3000`, choose **Create an assistant**, enter the organization and assistant names, then save. The API writes the organization, owner membership, and private draft assistant in one database transaction. This local development identity is not real sign-in; Entra External ID sign-in is required before hosted use.

## Azure deployment preparation

### 1. Confirm the subscription and region

- Sign in and verify that the account shows an active Azure free subscription and its credit/offer balances.
- Confirm Container Apps, Static Web Apps, and PostgreSQL availability and quota in the chosen region.
- Create a dedicated development resource group and set an Azure Cost Management budget/alert.
- Do not deploy to production from this development template.

### 2. Create PostgreSQL using the free offer

Create Azure Database for PostgreSQL Flexible Server in the portal and explicitly select **Free tier** if it is offered for the subscription and region. Choose the smallest eligible B1ms configuration, minimal storage, no high availability, and short backup retention. Do not assume a CLI/template deployment automatically opts into the free-tier offer.

Allowlist the `vector` extension in server parameters, then run `CREATE EXTENSION vector;` in the target database. Apply `db/migrations/202612150001_azure_postgres_tenant_foundation.sql`. The administrator applies the schema; the API must connect as the separate `expert_app` role created using `db/migrations/202612150002_azure_app_role.sql`. Set its password interactively and store it in a secret manager/secure deployment parameter, never in Git.

Configure PostgreSQL firewall rules for the Container Apps environment's outbound IP addresses only. Do not enable a broad `0.0.0.0` or all-Azure-services rule. Use TLS (`sslmode=require`).

### 3. Configure identity

Create an Entra External ID external tenant and register the dashboard and API. Configure the dashboard with Authorization Code + PKCE. Set API access-token audience and scopes. Read the exact issuer and JWKS URL from the tenant's OpenID configuration document; provide these as `oidcIssuer`, `oidcAudience`, and `oidcJwksUrl` during deployment.

The API helper in `apps/api/app/core/identity.py` validates JWT cryptographic signature and standard claims. Every protected route must use `require_authenticated_principal`, resolve the organization membership from the database, and set the validated `sub` as PostgreSQL `app.user_sub` using `SET LOCAL` inside the same transaction. Never accept organization identity from a request body or model output. Public widget chat uses a separate public policy path, not this dashboard identity.

### 4. Build and publish the API image

Build `apps/api/Dockerfile` from the repository root. Push it to a private GitHub Container Registry package. Create a least-privilege package read token and provide it to Bicep as `registryReadToken` using a secure parameter file excluded from Git. `apiImage` should be the immutable image reference to deploy.

### 5. Deploy Azure resources

Use Azure CLI to create the resource group, then run a Bicep what-if before deployment. Supply secure `databaseUrl` and registry token parameters, exact dashboard origin, Entra issuer/audience/JWKS values, and image name. Confirm the what-if shows only the expected development resources before applying it.

After provisioning, deploy the dashboard's static export (`apps/dashboard/out`) to the new Static Web App using the deployment token. Configure the API's CORS allowlist to the resulting dashboard origin and the widget's target origins. Set `LLM_PROVIDER=mock` unless intentionally validating a live OpenAI connection with spend controls.

### 6. Validate before any pilot

- Apply and inspect database migrations; verify RLS and role grants.
- Test organization A cannot read organization B's sources, chunks, conversations, handoffs, usage, or connector data.
- Test OIDC issuer, audience, expiry, and signature failures.
- Verify citations, abstention, origin checks, quotas, and API cold-start behavior.
- Configure an HTTPS email provider for human handoff; do not send SMTP through ACA by default.
- Review logs for privacy and secrets, and confirm Azure/OpenAI/email usage against budgets.

## Current implementation state

- Protected FastAPI tenant routes validate Entra access tokens and check organization membership; the dashboard now uses MSAL to sign in and attach API access tokens when configured.
- Local development still uses the development identity shortcut. Entra app registration, environment values, and linking any existing development workspace membership remain setup tasks.
- PostgreSQL tenant tables, RLS, safe website ingestion, full-text retrieval, assistant citations, abstention, usage limits, source refresh, the origin-scoped public widget, and opt-in human follow-up are implemented for the local prototype.
- Mock, OpenAI, and optional OpenRouter generation adapters are available; mock remains the default.
- Azure API/dashboard infrastructure and an optional email notifier are scaffolds, not a deployed or production-ready service.

Do not connect a public pilot until the Entra tenant is configured, Azure PostgreSQL and hosted RLS are verified, and the remaining isolation, OIDC, evaluation, reliability, and cost reviews are complete.
