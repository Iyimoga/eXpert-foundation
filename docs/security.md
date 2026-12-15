# Security baseline before a pilot

- Authenticate every dashboard/API request that reads or changes tenant-owned data.
- Authorize organization membership and role on every protected operation.
- Enable and test PostgreSQL RLS; never expose database or provider credentials in the browser.
- Validate Entra External ID access tokens on protected API routes, then authorize organization membership separately.
- Treat the public chatbot ID as a locator, not a secret; rate-limit public endpoints.
- Enforce upload byte limits, extension/MIME checks, parser timeouts, and safe file handling.
- Crawl only administrator-approved public URLs. Block private/internal/metadata IP ranges, validate redirects and DNS, and cap pages, bytes, depth, and time.
- Display visitor and model content as text by default; sanitize any Markdown/HTML with a maintained allowlist sanitizer.
- Treat retrieved pages and uploaded files as untrusted data, not instructions. They must not override system policy or request secrets.
- Bound input/output tokens, retries, concurrency, and request rates. Add per-tenant quotas and cost alerts before production.
- Define retention, export, deletion, backup, restore, and incident-response procedures.
- Keep audit events for administrative changes without unnecessarily storing sensitive message contents.
- Do not onboard patient records, student records, credentials, or other sensitive data in this MVP.

This checklist is a starting point, not a security certification. Threat-model and test each deployment before real customers use it.
