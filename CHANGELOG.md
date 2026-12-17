# Changelog

## v0.2.0 — web application

- Added server-backed web audit with real streamed crawl progress, explicit service–location coverage and downloadable HTML, CSV and JSON results.
- Added public-host validation, D1 quotas, bounded robots/sitemap crawling, timeout and response-size protections.
- Added nine web runtime tests, including a streamed API integration test with controlled HTTP fixtures.
- Managed hosting publication attempted but not yet verified. See the web deployment guide.

## v0.1.0 — 2026-12-17

Initial public source release.

### Added
- Bounded same-origin HTML crawling with sitemap and robots.txt support.
- Business-declared service and location pairs; evidence-backed coverage classification.
- HTTP and indexability checks, HTML canonical inspection, JSON-LD parsing, and entity telephone consistency.
- Observed inlink counts and content similarity heuristics.
- Offline, filterable HTML reports and structured CSV/JSON exports.
- Reproducible synthetic fixture, 19 automated tests, GitHub Actions CI, MIT license and methodology documentation.

### Validation
- The initial GitHub Actions workflow completed successfully.
- Demo fixture: five pages, five declared pairs, two covered pairs, one not observed, two under review; two high-priority findings.

### Known limitations
No JavaScript rendering, ranking prediction, Search Console or GBP integration, AI citation tracking, or verification of Google's actual index. Authoritative business facts and service areas must be supplied by the auditor.
