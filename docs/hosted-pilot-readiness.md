# Hosted pilot readiness

## Current decision

The pilot remains on hold for hosting. Local functional checks passed on 18 December 2026. No Azure resources were provisioned during this rehearsal.

## Local rehearsal

Start the API and dashboard using the commands in the README, then run

```powershell
Set-Location C:\Users\HomePC\Desktop\eXpert
.\scripts\check_pilot_smoke.ps1
```

The smoke check loads the dashboard, checks API health, and evaluates six representative Ace Tech Hub questions. It saves answers and citations under `evals/results/`. Use `-ApiOnly` when the dashboard is intentionally stopped.

The initial rehearsal passed the API and dashboard checks and all six answer checks. The local mock provider does not place paid model calls.

## Before inviting pilot visitors

| Item | Status |
|---|---|
| Approved public source and sample answers | Locally reviewed. Recheck after publishing new source content. |
| Dashboard and API startup | Local rehearsal passed. Hosted behavior remains untested. |
| Hosting budget and subscription | Await an owner decision on the subscription, region, spending limit and billing alerts. |
| Hosted database and application | Provisioning remains pending. Record the deployed versions and migration outcome when available. |
| Dashboard sign-in | Entra registration and configuration remain deferred until the accounts are available. |
| Source refresh | Local watcher works. A hosted schedule and its operator are still needed. |
| Email handoff | Mock recording is available locally. Live delivery remains deferred. |
| Pilot ownership | Assign a contact for source updates, visitor feedback and stopping the pilot. |

## Pilot operation

Start with one organization and approved public information. Record the deployment version, source refresh time, smoke-check results, answer feedback, response times and usage totals. Recheck representative answers after source or application changes.

If answers become unreliable or the service is unavailable, pause invitations and remove the widget from the pilot page until the owner confirms recovery. Keep a record of the issue and the last known working version.

The local smoke script targets localhost. Hosted smoke checks and measurements must be performed separately once hosting is available.
