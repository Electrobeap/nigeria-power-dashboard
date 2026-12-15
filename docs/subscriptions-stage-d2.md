# Stage D2: controlled Paystack sandbox readiness

Prepared 15 December 2026. Review-only; no merge, deployment, provider calls,
customer transactions or production configuration changes are authorised here.
Stage A-D1 account, ledger, entitlement and test architecture is retained.

## Existing infrastructure and approval boundary

The owner reports the following setup; this change does not independently inspect
credentials, database contents or Paystack account settings:

- Staging origin: `https://ndp-staging.onrender.com` (note the exact spelling).
- Dedicated PostgreSQL database migrated and pricing seeded.
- Paystack test API/plan checked; integration ID `2058165`.
- Pro: NGN 7,500/month, 750000 minor units; server-controlled monthly test plan.
- Render Free web service, with staging auto-deploy disabled.

Do not reseed prices, migrate populated data, provision a paid worker, enable live
keys or change production to make these tests pass. D2 adds no tables or migration.
Use only operator-controlled synthetic accounts and Paystack test instruments.
USD collection and live billing remain blocked, premium gating defaults off, and
the town/city Pro Preview remains enabled. Never use a personal settlement account.

## Webhook authentication

`POST /api/billing/paystack/webhook` verifies Paystack-Signature on bounded raw
bytes before JSON parsing. The complete whsec_ secret signs the timestamp/body
message with HMAC-SHA512. Timestamp skew is limited to 300 seconds in either
direction and digests use constant-time comparison. Rotation accepts matching v1
entries with a current or optional previous secret. Unknown header fields are
ignored; duplicate timestamps and oversized/malformed headers are rejected.

A present but invalid/empty new header always returns 401, even with a valid
legacy header. Legacy X-Paystack-Signature requires an explicit opt-in; it is off
by default. Do not enable it to conceal a failed new-signature configuration.
Retries receive fresh signing timestamps, so delivery age is not payment age.
See [Paystack's current webhook specification](https://paystack.com/docs/v2/developer-tools/integration/webhooks).

Acknowledgement still follows a committed, minimal BillingEvent insertion; a DB
failure returns 503 for retry. No provider HTTP call runs during ingestion.
Freshly signed duplicates retain the same raw-body digest. Account/event leases,
payment identity constraints, server-side verification and verified paid-through
periods still determine access. A webhook or callback alone cannot grant Pro.
Secrets, raw bodies, email tokens and card data are not persisted or logged.

### Signing-secret rotation

Generate the **test-mode** signing secret in the company Paystack dashboard.
Store the complete value in Render's staging secret configuration, never in Git.
For an approved rotation, put the old value in PAYSTACK_WEBHOOK_PREVIOUS_SECRET
and the new value in PAYSTACK_WEBHOOK_SECRET, then manually deploy staging.
Confirm current-key delivery before removing the previous value after the
provider overlap. If compromised, revoke/remove it immediately; do not keep a
compromised previous secret for compatibility. Keep clocks synchronised.

## Staging environment

Configure only the existing staging service, after review:

```dotenv
DEPLOYMENT_ENVIRONMENT=staging
BILLING_ENVIRONMENT=staging
APP_BASE_URL=https://ndp-staging.onrender.com
PAYSTACK_SANDBOX_ORIGIN=https://ndp-staging.onrender.com
PAYSTACK_TEST_INTEGRATION_ID=2058165
PAYSTACK_NGN_PRO_PLAN_CODE=<existing verified NGN monthly test plan code>
PAYSTACK_SECRET_KEY=<company test API secret>
PAYSTACK_WEBHOOK_SECRET=<company test-mode whsec_ signing secret>
PAYSTACK_WEBHOOK_PREVIOUS_SECRET=
PAYSTACK_WEBHOOK_ALLOW_LEGACY=false
ACCOUNTS_ENABLED=true
SUBSCRIPTIONS_ENABLED=true
PAYSTACK_TEST_CHECKOUT_ENABLED=true
LIVE_BILLING_ENABLED=false
USD_CHECKOUT_ENABLED=false
PREMIUM_GATING_ENABLED=false
PRO_PREVIEW_ENABLED=true
SESSION_COOKIE_SECURE=true
AUTH_EMAIL_ENABLED=true
AUTH_EMAIL_VERIFICATION_REQUIRED=true
AUTH_EMAIL_BACKEND=resend
AUTH_RESEND_API_KEY=<restricted sending API key>
AUTH_MAIL_FROM=<verified company sender address>
DATABASE_URL=<dedicated staging PostgreSQL URL>
SECRET_KEY=<strong staging-only session secret>
REQUIRE_DATABASE_ON_STARTUP=true
AUTO_CREATE_TABLES=false
RUN_MIGRATIONS_ON_STARTUP=false
HISTORY_CAPTURE_ENABLED=false
HISTORY_CAPTURE_ON_STARTUP=false
WEB_SCHEDULER_ENABLED=false
INDEXNOW_ENABLED=false
INDEXNOW_AUTO_NOTIFY_ENABLED=false
AD_RENDER_MODE=placeholder
```

The checkout flag above is **only for an owner-approved controlled staging test**;
the checked-in default remains false. Do not apply this block to production or
share staging secrets between services. Actual keys/plan codes are deliberately
not supplied here. No new environment variable is required for unchanged production.

Either DEPLOYMENT_ENVIRONMENT=staging or BILLING_ENVIRONMENT=staging suppresses
GA4/Clarity scripts, forces noindex/nofollow headers and public-page metadata,
uses private/no-store responses, disallows crawling in robots.txt, withholds the sitemap, and disables automatic
and manual IndexNow submission. Production defaults preserve existing SEO and
analytics. These controls are not access control; staging is publicly reachable
for Paystack webhooks. They cannot undo historical analytics/indexing records.

## Optional HTTPS mail

AUTH_EMAIL_BACKEND=smtp remains the default; existing STARTTLS settings continue
to work on infrastructure that permits SMTP. The optional resend adapter sends
plain-text account messages to a fixed HTTPS API, with certificate verification,
bounded timeouts/responses, no redirects, no inherited proxy and no automatic
transport failover. A content-derived idempotency key is supplied. No new package
is required. References: [send API](https://resend.com/docs/api-reference/emails/send-email),
[idempotency](https://resend.com/docs/dashboard/emails/idempotency-keys).

Owner prerequisites: approve the provider and its data-processing terms, verify
the sending domain, configure DNS authentication and supply a restricted key.
Check current free quotas and recipient restrictions; this change does not create
an account or authorise a paid email plan. Disable click/open tracking for account
mail in provider settings so one-time fragment links are not rewritten.

One-time token hashing, expiry, consumption, password-reset session revocation,
uniform account responses and the existing bounded asynchronous queue are
unchanged. Delivery failure logs only a safe error type, not recipients, tokens,
credentials or provider bodies. HTTPS failure does not mark an email verified.
The mail queue is in-memory and may be interrupted by process sleep/restart;
resend via the existing throttled account flow. It is not a durable mail outbox.

## Zero-additional-cost controlled billing worker

Use an existing trusted workstation to run the existing Flask CLI against the
**external TLS endpoint of the staging PostgreSQL database**, during a supervised
test window. No new Render service, cron job, queue service or unauthenticated
worker HTTP endpoint is introduced. The web app durably enqueues; the workstation
process uses the same leases, bounded batches and reconciliation as Stage C.

Render Free has no background-worker tier, shell or one-off-job support; SMTP
ports are blocked. Idle web services sleep and local files are ephemeral. Free
Postgres expires after 30 days and has no managed backups. Workspace quotas are
shared, so this is not an always-on production architecture. Check the current
[Render Free limits](https://render.com/docs/free) before testing. Do not use
keep-alive pings or paid upgrades as a workaround.

### Windows PowerShell procedure

1. Use a fresh checkout of the reviewed commit and a dedicated virtual environment.
   Do not use a checkout or shell containing production credentials or a production
   .env. Confirm the DB host/name in Render is the dedicated staging database.
2. Create a locally protected `.env.staging.local` with the settings above. Use the
   external staging DB URL with TLS (`sslmode=require` minimum; prefer verify-full
   with a trusted CA). Limit Render external DB access to the operator's IP for
   this window. The local and web processes must use the same staging integration,
   database and plan. Never paste credentials into terminal command history.
3. The file is ignored by Git. Check `git check-ignore .env.staging.local` and do
   not print its contents. Existing environment variables override dotenv values;
   use a dedicated shell and clear conflicting settings before loading this file.
4. Run the following **only after owner approval**:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --env-file .env.staging.local --app app billing-status
.\.venv\Scripts\python.exe -m flask --env-file .env.staging.local --app app billing-worker --once
.\.venv\Scripts\python.exe -m flask --env-file .env.staging.local --app app billing-status
```

Repeat --once after test events; each invocation queues due reconciliation and
processes at most 100 available events. For a supervised window, omit --once and
stop with Ctrl+C when finished. Do not run pytest against staging: fixtures destroy
tables. Do not run migrations or seed commands merely to start the worker.

If stopped midway, acknowledged events remain in PostgreSQL. Expired processing
leases become eligible after five minutes. Retry backoff and review-state handling
are unchanged. Re-run the worker after correcting errors, and inspect counts with
billing-status without exporting customer rows. For a reviewed failed event only:

```powershell
.\.venv\Scripts\python.exe -m flask --env-file .env.staging.local --app app billing-retry <reviewed-digest>
```

No records are deleted. A reconciliation pass scans bounded batches and rechecks
stale accounts. Repeat runs for larger backlogs; recovery of older missing invoices
still follows Stage C's provider replay procedure. A laptop shutdown pauses work,
not the durable queue; monitor pending/review rows and DB expiry. After the window,
stop the worker, remove temporary network access and securely remove local secrets.

## Manual deployment and acceptance checklist

- [ ] Review this PR, automated SQLite/PostgreSQL results and security boundaries.
- [ ] Owner approves the exact commit for **staging only**; leave auto-deploy off.
- [ ] Review staging DB isolation, expiry date and backup/export arrangements.
- [ ] Supply test signing secret and approved HTTPS mail sender/key; keep live/USD off.
- [ ] Manually deploy the reviewed commit to the existing staging service. No
      migration is required. Confirm health and the expected build commit.
- [ ] Check robots, noindex headers/meta and absence of GA4/Clarity in page source
      and browser network. Check the staging sitemap is unavailable.
- [ ] Configure the test webhook as
      `https://ndp-staging.onrender.com/api/billing/paystack/webhook` and callback as
      `https://ndp-staging.onrender.com/billing/paystack/callback`.
- [ ] Verify email delivery, one-time verification/reset links and monitored sender.
- [ ] Start the controlled worker. Test success, failed card/recovery, duplicate and
      resent webhooks, renewal failure, cancellation and paid-through expiry using
      synthetic users and documented Paystack test instruments only.
- [ ] Confirm no activation before verification; cross-check test provider records
      and staging ledger. Keep premium gating off unless separately approved for
      a staging-only authorization test. Automated tests exercise that gate locally.
- [ ] Stop the worker/test checkout when finished. Record outcomes without keys,
      message bodies, personal details or raw provider payloads.

Unit/integration fixtures are synthetic and block real network traffic. They are
not proof of genuine Paystack delivery, email deliverability or Render configuration.
The draft PR records executed test results. No genuine sandbox payment was run by
the coding task, and no live billing path or production settings were enabled.

## Rollback

Stop the local worker and disable staging test checkout. Leave live/USD/premium
flags off and retain noindex/analytics suppression. Do not drop tables or remove
event/payment audit records. Prefer disabling the sandbox over downgrading to an
old version that lacks new-signature verification or staging isolation. If code
rollback is necessary, have an operator preserve those controls and explicitly
review webhook configuration; never silently turn on legacy acceptance. Rotate a
leaked signing/mail/API credential through the owning provider and then reprocess
durable pending events with the reviewed worker. Production is outside this runbook.
