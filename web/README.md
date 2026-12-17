# LocalSearch Atlas web application

A functioning server-backed website auditor, not a static report viewer. It accepts public HTTPS websites and explicitly selected genuine service/location pairs, streams audit progress, renders evidence and supports HTML/CSV/JSON downloads. The bundled synthetic case is optional and clearly labeled.

## Runtime

Cloudflare Workers + D1. The web runtime is implemented in JavaScript because the managed hosting target supports Worker ES modules rather than Python. The existing Python CLI is still supported.

## Test locally

Node.js 22+. The automated tests use controlled HTTP fixture responses instead of probing real websites.

```bash
cd web
npm test
```

## Deployment

A Cloudflare account with Workers and D1 is required. Do not expose this Worker on a generic internal/network-capable server. The Worker relies on the deployed Cloudflare edge's [outbound fetch IP protections](https://developers.cloudflare.com/workers/runtime-apis/fetch/#outbound-fetch-ip-protections) as defense in depth. The D1 quota binding is mandatory and fails closed when unavailable.

```bash
cd web
npm install
npx wrangler login
npx wrangler d1 create atlas-quotas
cp wrangler.example.toml wrangler.toml
# replace REPLACE_WITH_YOUR_D1_DATABASE_ID with the actual ID from the previous command
npx wrangler d1 migrations apply atlas-quotas --remote
npm run deploy
```

The deploy command returns your hosted URL. Open it, enter an authorized HTTPS site, select legitimate scope, and run an audit. Validate the /health endpoint and a real authorized crawl before announcing the deployment publicly. Do not claim a hosted URL until the deployment succeeds.

## Deploy from GitHub Actions

Create a D1 database in your Cloudflare account, then configure these repository **Actions secrets** (never commit their values or share them in chat):

- `CLOUDFLARE_ACCOUNT_ID`
- `CLOUDFLARE_API_TOKEN` (scope to the intended account, Workers Scripts and D1 edit permissions)
- `ATLAS_D1_DATABASE_ID`

Open Actions → Deploy web application → Run workflow on main. The workflow is manual only, runs the web tests, applies D1 migrations, and deploys the Worker. Find the returned public URL in its deployment log. See [Cloudflare's official CI/CD guide](https://developers.cloudflare.com/workers/ci-cd/external-cicd/github-actions/). Configure a spending cap and verify the live audit before public promotion.

## Hosted safety controls and limits

- HTTPS public DNS hostnames only; IP literals, private/reserved names, credentials, custom ports, and self-host requests rejected.
- Same-origin requests; redirects are inspected manually and cannot expand crawl scope.
- Cloudflare outbound IP protection against private, reserved and internal addresses.
- Robots.txt must be available, plain text, or confirmed missing (404/410). Oversized policies or crawl delays over 3 seconds stop the audit.
- Maximum 8 page responses per request, 450 kB response body, 6.5-second fetch timeout, minimum 350 ms request pacing.
- Atomic D1 daily quotas: five audits per visitor fingerprint, three per target hostname and 100 globally; quota keys expire and are periodically cleaned.
- Requests require same-origin POST, JSON input, and explicit authorized-audit confirmation.
- Website content is not retained server-side. Reports are displayed in the visitor's browser.
- No raw HTML is served from target sites. Text is escaped, CSV formula prefixes are neutralized, and the frontend uses a restrictive CSP.

These are bounded safeguards, not a substitute for a formal security review or account-level spending caps. For larger audits, use the Python CLI only on authorized sites. The web parser is bounded and approximate; this is HTML-source analysis, not a browser render, ranking report, Google index checker, or AI citation measurement.
