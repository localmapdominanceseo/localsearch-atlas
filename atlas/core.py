"""Bounded, deterministic analysis. No ranking predictions."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, asdict
from html.parser import HTMLParser
from itertools import combinations
import json
import re
from urllib.parse import urljoin, urlsplit, urlunsplit

def normalized(value: str) -> str:
    return " ".join(re.findall(r"[\w]+", value.casefold()))

def mentions(text: str, aliases: list[str]) -> bool:
    body = " " + normalized(text) + " "
    return any(normalized(alias) and " " + normalized(alias) + " " in body for alias in aliases)

def url_normalize(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))

def origin(url: str) -> tuple:
    p = urlsplit(url)
    return p.scheme.lower(), p.hostname, p.port or (443 if p.scheme == "https" else 80)

@dataclass
class Page:
    url: str
    status: int = 200
    final_url: str = ""
    title: str = ""
    h1: list[str] = field(default_factory=list)
    canonical: list[str] = field(default_factory=list)
    robots: str = ""
    body: str = ""
    links: list[str] = field(default_factory=list)
    entities: list[dict] = field(default_factory=list)
    schema_errors: int = 0
    blocked: bool = False
    error: str = ""

    @property
    def indexable(self) -> bool:
        return not self.blocked and not self.error and self.status == 200 and not set(re.split(r"[\s,;:]+", self.robots.lower())) & {"noindex", "none"}

class Extractor(HTMLParser):
    def __init__(self, url: str):
        super().__init__(convert_charrefs=True)
        self.page = Page(url)
        self.active = ""
        self.buffer = []
        self.hidden = []
        self.text = []
        self.body_depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "noscript", "template"):
            self.hidden.append(tag)
            if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
                self.active, self.buffer = "json", []
        if tag in ("title", "h1") and not self.hidden:
            self.active, self.buffer = tag, []
        if tag == "body":
            self.body_depth += 1
        if tag == "a" and a.get("href"):
            url = urljoin(self.page.url, a["href"])
            if urlsplit(url).scheme in ("http", "https"):
                self.page.links.append(url_normalize(url))
        if tag == "link" and "canonical" in (a.get("rel") or "").lower().split() and a.get("href"):
            self.page.canonical.append(url_normalize(urljoin(self.page.url, a["href"])))
        if tag == "meta" and (a.get("name") or "").lower() in ("robots", "googlebot"):
            self.page.robots += " " + (a.get("content") or "")

    def handle_data(self, data):
        if self.active:
            self.buffer.append(data)
        if self.body_depth and not self.hidden:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "body":
            self.body_depth = max(0, self.body_depth - 1)
        if tag == self.active or (tag == "script" and self.active == "json"):
            raw = " ".join(self.buffer).strip() if self.active != "json" else "".join(self.buffer)
            if self.active == "title":
                self.page.title = raw
            elif self.active == "h1":
                self.page.h1.append(raw)
            else:
                try:
                    self.page.entities.extend(nodes(json.loads(raw)))
                except (ValueError, RecursionError):
                    self.page.schema_errors += 1
            self.active, self.buffer = "", []
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()

    def result(self):
        self.page.body = " ".join(self.text)
        self.page.links = sorted(set(self.page.links))
        return self.page

def nodes(obj):
    if isinstance(obj, list):
        for item in obj:
            yield from nodes(item)
    elif isinstance(obj, dict):
        if "@type" in obj:
            yield obj
        for value in obj.values():
            if isinstance(value, (dict, list)):
                yield from nodes(value)

def parse_page(url: str, html: str, status: int = 200, xrobots: str = "") -> Page:
    parser = Extractor(url)
    parser.feed(html)
    parser.close()
    p = parser.result()
    p.status, p.final_url = status, url
    p.robots += " " + xrobots
    return p

def validate_config(config: dict) -> dict:
    if not isinstance(config, dict):
        raise ValueError("Configuration must be an object")
    for fieldname in ("locations", "services"):
        values = config.get(fieldname)
        if not isinstance(values, dict) or not values:
            raise ValueError(f"{fieldname} must be a non-empty object of names to alias lists")
        for name, aliases in values.items():
            if not isinstance(name, str) or not name.strip() or not isinstance(aliases, list) or not all(isinstance(a,str) and a.strip() for a in aliases):
                raise ValueError(f"Invalid entry in {fieldname}")
    coverage = config.get("coverage")
    if not isinstance(coverage, list) or not coverage:
        raise ValueError("coverage must explicitly list served [location, service] pairs")
    seen = set()
    for pair in coverage:
        if not isinstance(pair,list) or len(pair) != 2 or not all(isinstance(i,str) for i in pair) or pair[0] not in config["locations"] or pair[1] not in config["services"]:
            raise ValueError(f"Unknown coverage pair: {pair!r}")
        if tuple(pair) in seen:
            raise ValueError(f"Duplicate coverage pair: {pair}")
        seen.add(tuple(pair))
    if not isinstance(config.get("business", {}), dict):
        raise ValueError("business must be an object")
    return config

def _tokens(text):
    return set(re.findall(r"\b\w{3,}\b", text.casefold()))

def _phone(value):
    return re.sub(r"\D", "", str(value))

def classify(p: Page, config: dict):
    # Strong signals only: both aliases must co-occur in title, H1s or URL path.
    heading = " ".join([p.title, *p.h1, urlsplit(p.url).path])
    return ([name for name, aliases in config["locations"].items() if mentions(heading,[name,*aliases])],
            [name for name, aliases in config["services"].items() if mentions(heading,[name,*aliases])])

def audit(pages: list[Page], config: dict, complete: bool = False, source: str = "unknown") -> dict:
    validate_config(config)
    findings = []
    def add(code, severity, url, evidence, action, confidence="observed"):
        findings.append(dict(code=code, severity=severity, url=url, evidence=evidence, action=action, confidence=confidence))
    inbound = Counter(link for p in pages if p.indexable for link in p.links)
    page_rows = []
    for p in sorted(pages, key=lambda p:p.url):
        locs, svcs = classify(p,config)
        if p.blocked:
            add("ROBOTS_BLOCKED","review",p.url,"URL not fetched: robots policy","Confirm intended crawler access")
        elif p.error:
            add("FETCH_UNVERIFIED","review",p.url,p.error,"Retry or inspect manually")
        elif p.status != 200:
            add("HTTP_STATUS","review" if 300 <= p.status < 400 else "high",p.url,f"HTTP {p.status}; target: {p.final_url or 'unknown'}","Review target and redirect intent")
        else:
            if not p.indexable:
                add("NOINDEX","high",p.url,p.robots.strip(),"Confirm indexability intent")
            if len(set(p.canonical)) > 1:
                add("CANONICAL_CONFLICT","high",p.url,str(p.canonical),"Resolve conflicting declarations")
            elif not p.canonical:
                add("CANONICAL_MISSING","review",p.url,"No HTML canonical observed","Verify canonical strategy")
            elif p.canonical[0] != p.url:
                add("CANONICAL_ALTERNATE","review",p.url,p.canonical[0],"Verify whether alternate canonical is intentional")
            if not p.title:
                add("TITLE_MISSING","review",p.url,"No title observed","Add a descriptive title")
            if p.schema_errors:
                add("JSONLD_INVALID","review",p.url,f"{p.schema_errors} invalid JSON-LD blocks","Validate structured data")
            for ent in p.entities:
                # Configured expected business telephone only; skip other businesses and absent fields.
                expected = config.get("business",{})
                if expected.get("name") and normalized(str(ent.get("name",""))) == normalized(expected["name"]):
                    phone = ent.get("telephone")
                    if phone and expected.get("telephone") and _phone(phone) != _phone(expected["telephone"]):
                        add("ENTITY_PHONE_MISMATCH","high",p.url,f"Observed {phone}; expected {expected['telephone']}","Verify actual business telephone; correct inconsistent data")
            if locs and svcs and not inbound[p.url] and urlsplit(p.url).path != "/":
                add("NO_OBSERVED_INLINKS","review",p.url,"Zero links from successfully fetched indexable pages","Check navigation and crawl coverage","heuristic")
        page_rows.append({**asdict(p),"body":None,"locations":locs,"services":svcs,"indexable":p.indexable,"inlinks":inbound[p.url]})
    matrix = []
    for loc, svc in config["coverage"]:
        matched = [p for p in page_rows if loc in p["locations"] and svc in p["services"]]
        viable = [p for p in matched if p["indexable"] and len(set(p["canonical"])) == 1 and p["canonical"][0] == p["url"]]
        state = "covered" if len(viable)==1 and len(matched)==1 else "review" if matched else "not_observed"
        matrix.append(dict(location=loc,service=svc,state=state,urls=[p["url"] for p in matched],viable_urls=[p["url"] for p in viable]))
        if state == "not_observed":
            add("COVERAGE_NOT_OBSERVED","review","",f"{loc} / {svc}: no matching title, H1 or URL signals","Review existing site structure and business needs; do not create a page automatically","heuristic")
        elif state == "review":
            add("COVERAGE_REVIEW","review","",f"{loc} / {svc}: {len(matched)} candidates, {len(viable)} self-canonical indexable candidates","Inspect matching pages and intended coverage","heuristic")
    eligible = [(p,_tokens(p.body)) for p in pages if p.indexable and all(classify(p,config))]
    for (a,at),(b,bt) in combinations(eligible,2):
        if min(len(at),len(bt)) < 35:
            continue
        sim = len(at & bt)/len(at | bt)
        if sim >= .85:
            add("CONTENT_SIMILARITY","review",a.url,f"Jaccard token overlap {sim:.1%} with {b.url}","Review meaningful differentiation; similarity is not proof of doorway abuse","heuristic")
    return dict(version="0.1.0",source=source,complete=complete, summary={"pages":len(pages),"coverage_pairs":len(matrix),"covered":sum(x["state"]=="covered" for x in matrix),"not_observed":sum(x["state"]=="not_observed" for x in matrix),"review":sum(x["state"]=="review" for x in matrix),"high_findings":sum(x["severity"]=="high" for x in findings)},matrix=matrix,findings=findings,pages=page_rows)
