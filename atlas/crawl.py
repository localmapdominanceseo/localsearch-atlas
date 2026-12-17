"""Small bounded same-origin crawler, intended for authorized audits from a local CLI."""
from collections import deque
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit, urljoin
import xml.etree.ElementTree as ET
from .core import Page, parse_page, origin, url_normalize

USER_AGENT = "LocalSearchAtlas/0.1 (+authorized-site-audit)"
MAX_BYTES = 3_000_000

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def fetch(url, timeout=10):
    request = Request(url,headers={"User-Agent":USER_AGENT, "Accept":"text/html,application/xml,text/plain"})
    try:
        response = build_opener(NoRedirect()).open(request,timeout=timeout)
    except HTTPError as e:
        response = e
    with response:
        raw = response.read(MAX_BYTES + 1)
        if len(raw)>MAX_BYTES:
            raise ValueError("Response exceeds size limit")
        return response.status,response.headers,raw.decode(response.headers.get_content_charset() or "utf-8",errors="replace")

def crawl(start, max_pages=100, delay=.25, timeout=10):
    if not 1 <= max_pages <= 500 or delay < .1:
        raise ValueError("max-pages must be 1–500 and delay at least 0.1 seconds")
    start=url_normalize(start)
    parts=urlsplit(start)
    if parts.scheme not in ("http","https") or not parts.hostname or parts.username or parts.password:
        raise ValueError("Use an HTTP(S) URL without embedded credentials")
    base=origin(start)
    root=f"{parts.scheme}://{parts.netloc}"
    robot=RobotFileParser()
    try:
        status,_,body=fetch(root+"/robots.txt",timeout)
        if status==200:
            robot.parse(body.splitlines())
        elif status in (404,410):
            robot.parse([])
        else:
            raise ValueError(f"robots.txt returned {status}; crawl not attempted")
    except (URLError,OSError) as exc:
        raise ValueError(f"robots.txt unavailable; crawl not attempted: {exc}") from exc
    # Robot crawl delay is optional and respected where present.
    delay=max(delay,robot.crawl_delay("LocalSearchAtlas") or 0)
    queue=deque([start])
    visited=set()
    pages=[]
    def enqueue(u):
        try:
            u=url_normalize(u)
            if origin(u)==base and not urlsplit(u).username and not urlsplit(u).password and u not in visited and u not in queue:
                queue.append(u)
        except ValueError:
            return
    # Only same-origin sitemap URLs; one level of sitemap indexes.
    sitemaps=[root+"/sitemap.xml"]
    sitemaps.extend(robot.site_maps() or [])
    sitemap_seen=set()
    for depth in range(2):
        pending=list(dict.fromkeys(sitemaps))[:20]
        sitemaps=[]
        for sm in pending:
            try:
                if origin(sm)!=base or sm in sitemap_seen or not robot.can_fetch("LocalSearchAtlas",sm): continue
                sitemap_seen.add(sm)
                time.sleep(delay)
                status,_,body=fetch(sm,timeout)
                if status!=200:continue
                if "<!DOCTYPE" in body.upper() or "<!ENTITY" in body.upper():continue
                xml=ET.fromstring(body)
                for node in xml.findall(".//{*}loc")[:max_pages*4]:
                    if node.text:
                        if xml.tag.endswith("sitemapindex"):sitemaps.append(node.text.strip())
                        else:enqueue(node.text.strip())
            except (ValueError,ET.ParseError,OSError,URLError):continue
    while queue and len(pages)<max_pages:
        url=queue.popleft()
        visited.add(url)
        if not robot.can_fetch("LocalSearchAtlas",url):
            pages.append(Page(url,status=0,blocked=True))
            continue
        try:
            time.sleep(delay)
            status,headers,body=fetch(url,timeout)
            if 300<=status<400 and headers.get("Location"):
                target=url_normalize(urljoin(url,headers["Location"]))
                pages.append(Page(url,status=status,final_url=target))
                enqueue(target)
                continue
            if status==200 and "html" not in headers.get("Content-Type","").lower():
                pages.append(Page(url,status=status,error="Non-HTML response"))
                continue
            p=parse_page(url,body,status,", ".join(headers.get_all("X-Robots-Tag",[])))
            pages.append(p)
            for link in p.links:enqueue(link)
        except (ValueError,OSError,URLError) as exc:
            pages.append(Page(url,status=0,error=str(exc)))
    return pages, not queue and not any(p.error or p.blocked for p in pages)

def load_fixture(folder, base):
    pages=[]
    for file in sorted(Path(folder).rglob("*.html")):
        rel=file.relative_to(folder).as_posix()
        path=rel[:-10] if rel.endswith("index.html") else rel
        pages.append(parse_page(urljoin(base.rstrip("/")+"/",path),file.read_text(encoding="utf-8")))
    return pages
