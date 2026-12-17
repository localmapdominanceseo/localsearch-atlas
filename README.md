# LocalSearch Atlas

**Evidence-first search architecture analysis for service-area and multi-location websites.**

[![Tests](https://github.com/localmapdominanceseo/localsearch-atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/localmapdominanceseo/localsearch-atlas/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](pyproject.toml)

![Illustrated preview of the actual synthetic roofing audit: five pages, five declared service-location pairs, two covered pairs, and two high-priority findings](docs/assets/audit-preview.png)

*Report preview based on the reproducible synthetic fixture. This is an explanatory graphic, not a browser screenshot or client outcome.*

**Explore the evidence:** [HTML demo report source](docs/index.html) · [JSON output](docs/audit.json) · [Coverage CSV](docs/matrix.csv) · [Findings CSV](docs/findings.csv) · [Changelog](CHANGELOG.md)

LocalSearch Atlas turns a declared business service-area plan and a bounded website crawl into a coverage matrix, an observed page inventory, and actionable technical findings. Built for local SEO specialists, agencies, developers and multi-location teams.

Unlike a generic site score, Atlas reports the URL, observed evidence, and review action for each finding. It never predicts a search ranking or automatically recommends generating city pages.

## Web application (v0.2.0)

The server-backed [web application](web/README.md) adds a live audit form, streamed progress, coverage and technical findings, evidence-driven reporting, and HTML/CSV/JSON downloads. It uses a bounded Cloudflare Worker and a D1 quota database. The public deployment is not yet verified; use the deployment guide to run it on your own Cloudflare account.

## Quick start

Python 3.10+; no third-party runtime dependencies or paid APIs.

```bash
git clone https://github.com/localmapdominanceseo/localsearch-atlas.git
cd localsearch-atlas
python -m atlas fixture examples/site --config examples/config.json --out demo-report
```

Open `demo-report/index.html` in a browser. The sample is synthetic, not a client result.

## Live website audit

Only crawl websites you are authorized to audit. Use a low request rate and keep the page budget modest. Copy `examples/config.json` and modify the service areas, business details and aliases to reflect the actual business.

```bash
python -m atlas crawl https://example.com --config examples/config.json --max-pages 100 --delay 0.5 --out audit
```

Atlas respects robots.txt for its crawler user agent, limits the crawl to the supplied origin, does not automatically follow redirects, and samples HTML pages. The first release does not execute JavaScript.

## Configuration

```json
{
  "business": {"name": "Example Roofing Co", "telephone": "214-555-0100"},
  "locations": {"Plano": [], "Frisco": []},
  "services": {"Roof Repair": ["roof repairs"]},
  "coverage": [["Plano", "Roof Repair"]]
}
```

The explicit **coverage** list is the source of truth: Atlas never assumes a business serves every service in every location. Aliases use case-insensitive token boundary matching. A combination can be covered by an existing page; it does not require a separate landing page.

## What v0.1 implements

- Same-origin HTTP crawl, sitemap discovery and robots.txt handling
- HTML title, H1, canonical, robots headers/meta, links and JSON-LD extraction
- Explicit service–location coverage matrix
- Candidate classification from title, headings and path
- Basic HTTP, canonical, noindex and malformed structured-data findings
- Observed inbound link counts and potential orphan candidates
- Telephone consistency against configured business identity
- Near-duplicate content candidates using token-set Jaccard similarity
- Standalone filterable HTML dashboard, JSON evidence and CSV exports
- Offline reproducible demo, automated tests and CI workflow

## Outputs

| File | Purpose |
| --- | --- |
| index.html | Portable visual audit; filters by severity and issue |
| audit.json | Structured inventory, findings and coverage |
| matrix.csv | Coverage review with candidate and viable URLs |
| findings.csv | Evidence, severity and recommended review |

Use `--fail-on-high` to return exit code 1 when high-priority findings exist; normal successful runs return 0, invalid inputs or crawl setup failures return 2.

## Methodology

See [methodology](docs/METHODOLOGY.md) and [roadmap](docs/ROADMAP.md).

**Limits:** indexable means basic HTML/HTTP signals observed by this tool, not indexed by Google. A missing match can reflect sparse coverage, a crawl limit, JavaScript-rendered pages, aliases, or site architecture. An alternate canonical can be intentionally configured. Similarity is not evidence of a doorway-page policy violation. Atlas checks neither Google Maps rank nor AI citations. It does not access GBP or GSC in this release.

## Test and contribute

```bash
python -m unittest discover -s tests -v
```

Issues, test fixtures, documentation improvements and focused pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

MIT licensed. No telemetry. Reports are written locally; do not publish reports containing sensitive client information.
