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

Install Node.js with npm and Docker Desktop. Start Docker Desktop before opening eXpert. The startup script manages a project-local Python 3.12 environment automatically. The first run needs internet access to download Python and dependencies.

Open two PowerShell windows. In window 1 run

```powershell
Set-Location C:\Users\HomePC\Desktop\eXpert
.\scripts\start_api.ps1
```

Keep it open. The script prepares Python, starts PostgreSQL, applies migrations and starts the API. In window 2 run

```powershell
Set-Location C:\Users\HomePC\Desktop\eXpert
.\scripts\start_dashboard.ps1
```

Open http://localhost:3000. Stop either server with Ctrl+C. Use the same commands for subsequent starts. Python activation is unnecessary. If the environment breaks, the startup script backs it up and recreates it from the project-local Python installation.

The local database uses pgvector and a restricted `expert_app` role. `.env.example` includes local-only database credentials and a development identity for trying workspace creation. `DEV_AUTH_SUBJECT` is rejected unless `APP_ENV=development`; never set it in Azure or production.

### Local source freshness checks

With the API running, check which sources are due without changing them.

```powershell
.\scripts\check_source_freshness.ps1 -DryRun
```

Run a single refresh check with `.\scripts\check_source_freshness.ps1` or keep checking every hour with the following command.

```powershell
.\scripts\check_source_freshness.ps1 -Watch
```

By default, ready website sources are refreshed after 24 hours since their last check or successful indexing. Use `-MaximumAgeHours` and `-IntervalMinutes` to change the timing. A recorded failed refresh is retried when the maximum age elapses. Use Ctrl+C to stop watching. This local watcher must remain running and the API must be available. Use `-Force` for an explicit refresh of ready sources.

Run `.\scripts\test_source_freshness.ps1` to check the freshness rules locally.

### Dashboard sign-in

The dashboard uses Microsoft Authentication Library (MSAL) with the authorization code flow and PKCE. Leave the frontend Entra values blank for local development; the API then uses `DEV_AUTH_SUBJECT`. To use real sign-in, register the dashboard as a **single-page application**, configure its exact redirect URL, expose an API access scope, and grant the dashboard permission to request that scope. For an External ID tenant, the authority uses its `ciamlogin.com` domain. ([Microsoft Entra External ID SPA setup](https://learn.microsoft.com/en-us/entra/external-id/customers/tutorial-single-page-app-react-sign-in-prepare-app), [MSAL Browser initialization](https://learn.microsoft.com/en-us/entra/msal/javascript/browser/initialization))

Copy `apps/dashboard/.env.example` to `apps/dashboard/.env.local` and set:

- `NEXT_PUBLIC_ENTRA_CLIENT_ID`: the dashboard SPA application's client ID.
- `NEXT_PUBLIC_ENTRA_AUTHORITY`: the External ID authority, such as `https://<tenant-subdomain>.ciamlogin.com/`.
- `NEXT_PUBLIC_ENTRA_API_SCOPE`: the API scope, such as `api://<api-app-client-id>/access_as_user`.
- `NEXT_PUBLIC_API_BASE_URL`: the API's reachable base URL.

In the root `.env`, set `OIDC_ISSUER` and `OIDC_JWKS_URL` to the `issuer` and `jwks_uri` from the External ID OpenID configuration document at `https://<tenant-subdomain>.ciamlogin.com/<tenant-id>/v2.0/.well-known/openid-configuration`. Set `OIDC_AUDIENCE` to the API app's client ID when it issues v2 access tokens. Keep `DEV_AUTH_SUBJECT` limited to local development. Frontend values are public identifiers; do not put client secrets in the dashboard.

To test real sign-in locally, register `http://localhost:3000` as the SPA redirect URI, grant the SPA delegated permission to the API scope, set both environment files, then restart the API and dashboard. Sign in and create a temporary test workspace; the existing local workspace belongs to `DEV_AUTH_SUBJECT`, so it will not automatically appear under the Entra user's identity. Confirm the dashboard shows the signed-in account and that the new workspace loads. The API validates the access token's signature, issuer, and audience on the protected workspace request. The tenant and application registrations must be configured before this test can run.

### Human follow-up

The dashboard can store an organization's support email. When the assistant abstains, a visitor may explicitly choose to send that question to the team; the widget tells them what will be shared and asks them not to include sensitive or personal records. Requests are saved with delivery status for managers. The widget offers this when a support email is saved and the API provider is configured. The current local setting `SUPPORT_EMAIL_PROVIDER=mock` records a test handoff and deliberately sends no email; the widget labels this **Test request recorded**. For live delivery, configure a Resend sending API key and a verified sender address/domain, set `SUPPORT_EMAIL_PROVIDER=resend`, `SUPPORT_EMAIL_API_KEY`, and `SUPPORT_EMAIL_FROM` in the root `.env`, then restart the API. Use a sending-only key and keep it out of the dashboard and chat. Resend accepts requests only when the sender is authorized for the account; see [Resend email API](https://resend.com/features/email-api) and [domain verification guide](https://resend.com/docs/dashboard/domains/introduction). Apply the migrations with `python scripts/setup_local_database.py` after updating the API package.

After pulling a new application change, update the local Python package and apply any new migrations with:

```powershell
pip install -e ".[dev]"
python scripts/setup_local_database.py
```

The source workflow accepts an administrator-approved public HTTPS page, then indexes that page and up to nine linked pages on the same hostname, prioritizing course and program links. It stores extracted text in tenant-scoped PostgreSQL chunks and uses PostgreSQL full-text search without paid embeddings. It rejects private/local destinations, rechecks DNS at connection time, limits redirects, page count, crawl time, and page size.

Use the two startup commands above to run the API and dashboard.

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
