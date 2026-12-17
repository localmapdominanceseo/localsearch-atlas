# Methodology and interpretation

## Population and scope

A user declares legitimate service/location pairs. Atlas crawls the starting origin and discovered same-origin links, including sitemap links subject to robots policy and limits. A drained queue is not proof of complete website coverage. Live HTTP responses, errors, redirects and blocked URLs are reported as observed, not silently treated as missing.

## Coverage

Candidates match location and service terms in title, H1 or URL path. "Covered" means exactly one observed matching candidate with HTTP 200, no observed noindex and a self-canonical HTML declaration. "Review" means other matching evidence exists but does not meet this conservative definition. "Not observed" means no candidate matched these signals, not that the business needs a dedicated landing page. The method is lexical, not semantic.

## Rule interpretation

- High: measured HTTP failures, noindex observations, conflicting canonicals or configured entity phone conflicts. They still require review of intent.
- Review: missing canonical/title, alternate canonicals, redirects, errors, blocked pages, malformed JSON-LD, sparse inlinks or candidate coverage issues.
- Heuristic: zero observed inlinks, service coverage, content similarity.
- Observed findings are properties of the fetched source; they are not necessarily business-impacting problems.

Similarity compares sets of words of length three or longer, only for recognized service/location candidate pages with at least 35 distinct tokens. Boilerplate can cause false positives. Similarity >=85% triggers a review, not a spam designation.

Telephone comparisons strip non-digits; country-code differences can require manual review. The initial implementation matches JSON-LD nodes by normalized configured business name and compares only explicitly provided phone fields. It does not verify ownership or location identity.

## Limitations

No headless rendering, hreflang validation, externally linked NAP verification, redirect-chain graph, Search Console, GBP, ranking reports or AI answer measurement. Sitemap parsing is bounded to two levels and samples URLs; JSON-LD syntax validation is not full Schema.org validation. Canonical checks inspect HTML only. Robots rules use Python's standard parser and do not emulate every crawler's implementation. HTTP fetches use timeout and body size caps. This is a trusted local CLI, not a public arbitrary-URL scanning service. Avoid untrusted targets and do not expose it as a network service without a security review.
