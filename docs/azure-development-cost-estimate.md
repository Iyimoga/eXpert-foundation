# Azure development cost estimate

Estimate prepared 18 December 2026 for South Africa North, USD, pay-as-you-go. The target budget is $10 per month. No cloud resources have been created.

## Always-on database

Microsoft's public [Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) returned $0.0215 per hour for PostgreSQL Flexible Server B1ms compute and $0.151 per GB-month for standard provisioned storage in this region.

| Component | Assumption | Estimated monthly cost |
|---|---|---:|
| PostgreSQL compute | 730 hours × $0.0215 | $15.70 |
| PostgreSQL storage | 32 GB × $0.151 | $4.83 |
| Database subtotal | Before extras | $20.53 |

Microsoft documents 32 GiB as the minimum provisioned storage. The estimate treats this as 32 billable GB for planning. The actual meter and invoice can differ.

## Other components

- Static Web Apps Free is a possible dashboard plan, subject to plan eligibility and limits.
- Container Apps Consumption has monthly free grants per subscription. Usage beyond them can be billed.
- Logs, image storage or registry, backups beyond the included allowance, outbound traffic, taxes and other services can add charges. No allowance for these is included in the database subtotal.

Sources include [PostgreSQL compute and storage](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/concepts-compute-storage), [Container Apps billing](https://learn.microsoft.com/en-us/azure/container-apps/billing), [Static Web Apps plans](https://learn.microsoft.com/en-us/azure/static-web-apps/plans), and [backup billing](https://learn.microsoft.com/en-us/azure/postgresql/backup-restore/concepts-backup-restore).

## Limited-hours scenario

At 100 compute hours, database compute is approximately $2.15 and storage approximately $4.83, totaling $6.98 before extras. Stopped servers still incur storage costs and automatically restart after seven days. This scenario needs active monitoring and cannot guarantee the $10 target. See [stopping a server](https://learn.microsoft.com/en-us/azure/postgresql/configure-maintain/how-to-stop-server).

Azure pay-as-you-go budgets send alerts and do not impose a hard spending cap. See [Microsoft's budget guidance](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets).

Keep development local until the owner chooses a higher budget or explicitly accepts the risks of a limited-hours cloud experiment. Check current portal prices and availability before creating resources.
