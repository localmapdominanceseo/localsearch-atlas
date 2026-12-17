"""Portable, offline HTML and machine-readable audit results."""
import csv
from html import escape
import json
from pathlib import Path

def write_report(report, out):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    (out/"audit.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    for name, fields in (("findings",["code","severity","url","evidence","action","confidence"]),("matrix",["location","service","state","urls","viable_urls"])):
        with (out/f"{name}.csv").open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=fields)
            writer.writeheader()
            for row in report[name]:
                def safe(v):
                    v="; ".join(v) if isinstance(v,list) else str(v)
                    return "'"+v if v.lstrip().startswith(("=","+","-","@")) else v
                writer.writerow({k:safe(row[k]) for k in fields})
    (out/"index.html").write_text(render(report),encoding="utf-8")

def render(r):
    def e(v): return escape(str(v),quote=True)
    s=r["summary"]
    metrics="".join(f'<div class="metric"><span>{e(label)}</span><strong>{s[key]}</strong></div>' for key,label in (("pages","Pages observed"),("coverage_pairs","Declared service areas"),("covered","Covered pairs"),("high_findings","High-priority findings")))
    locs=list(dict.fromkeys(m["location"] for m in r["matrix"]))
    svcs=list(dict.fromkeys(m["service"] for m in r["matrix"]))
    lookup={(m["location"],m["service"]):m for m in r["matrix"]}
    grid="<thead><tr><th>Location</th>"+"".join(f"<th>{e(svc)}</th>" for svc in svcs)+"</tr></thead><tbody>"
    for loc in locs:
        grid+=f"<tr><th>{e(loc)}</th>"
        for svc in svcs:
            m=lookup.get((loc,svc))
            if not m:
                grid+="<td class='muted'>Not declared</td>"
            else:
                label={"covered":"Covered","review":"Review","not_observed":"Not observed"}[m["state"]]
                grid+=f'<td title="{e("; ".join(m["urls"]))}"><span class="pill {e(m["state"])}">{label}</span></td>'
        grid+="</tr>"
    grid+="</tbody>"
    findings="".join(f'<tr data-severity="{e(f["severity"])}"><td><span class="pill {e(f["severity"])}">{e(f["severity"])}</span><br><small>{e(f["confidence"])}</small></td><td><b>{e(f["code"])}</b><br><small>{e(f["url"])}</small></td><td>{e(f["evidence"])}</td><td>{e(f["action"])}</td></tr>' for f in r["findings"])
    pages="".join(f'<tr><td>{e(p["url"])}</td><td>{p["status"] or "—"}</td><td>{e(p["title"])}</td><td>{e(", ".join(p["locations"]))}</td><td>{e(", ".join(p["services"]))}</td><td>{p["inlinks"]}</td></tr>' for p in r["pages"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>LocalSearch Atlas | Architecture audit</title><style>
    *{{box-sizing:border-box}} body{{margin:0;font:15px/1.5 system-ui,sans-serif;background:#f3f6f8;color:#172d3d}} header{{background:#112d3d;color:#fff;padding:24px 5vw;display:flex;align-items:center;justify-content:space-between;gap:20px}}header b{{font-size:22px;letter-spacing:-.6px}}header span{{color:#a8c4d0;font-size:12px}}main{{max-width:1280px;margin:auto;padding:32px 5vw}}h1{{font-size:32px;margin:0 0 6px;letter-spacing:-1px}}h2{{font-size:19px;margin:0 0 12px}}p{{margin:6px 0 20px;color:#526774}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:28px 0}}.metric,section{{background:white;border:1px solid #dae4ea;border-radius:12px;padding:20px}}.metric span{{color:#526774;font-size:13px}}.metric strong{{display:block;font-size:30px;margin-top:4px}}section{{margin:18px 0}}.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%;text-align:left}} th,td{{padding:12px;border-bottom:1px solid #e6edf1;vertical-align:top;overflow-wrap:anywhere}}thead th{{font-size:12px;text-transform:uppercase;letter-spacing:.04em;background:#f0f5f7;color:#49606e}}.pill{{border-radius:5px;padding:4px 8px;font-size:12px;font-weight:600;white-space:nowrap}}.covered{{color:#126047;background:#ddf5e9}}.review{{color:#785109;background:#fff1cf}}.not_observed,.high{{color:#9d303e;background:#fde6e8}}.muted,small{{color:#617581;font-size:12px}}.toolbar{{display:flex;gap:10px;flex-wrap:wrap;justify-content:space-between;align-items:center}}button,select,input{{font:inherit;border:1px solid #c5d4dc;border-radius:7px;padding:8px;background:white}}a{{color:#256389}}footer{{color:#617581;font-size:12px;padding:18px 0}}@media(max-width:650px){{.metrics{{grid-template-columns:repeat(2,1fr)}}main{{padding:20px 4vw}}section{{padding:13px}}header{{padding:16px 4vw}}}}
    </style></head><body><header><b>LocalSearch Atlas</b><span>Open-source / v{e(r["version"])}</span></header><main><h1>Search architecture audit</h1><p>{e(r["source"])} · {"Discovered queue exhausted (not proof of complete site coverage)" if r["complete"] else "Partial or fixture evidence; coverage is not a ranking assessment"}</p>
    <div class="metrics">{metrics}</div><section><h2>Declared service–location coverage</h2><p>Coverage reflects observed title, heading and URL signals plus basic technical checks. Not observed is not evidence that a new page is required.</p><div class="scroll"><table>{grid}</table></div></section>
    <section><div class="toolbar"><h2>Findings ({len(r["findings"])})</h2><div><label for="level">Severity </label><select id="level"><option value="">All</option><option value="high">High</option><option value="review">Review</option></select> <label for="search">Search </label><input id="search" placeholder="URL or issue"></div></div><div class="scroll"><table id="findings"><thead><tr><th>Priority</th><th>Finding / URL</th><th>Evidence</th><th>Recommended review</th></tr></thead><tbody>{findings}</tbody></table></div></section>
    <section><h2>Observed page inventory</h2><div class="scroll"><table><thead><tr><th>URL</th><th>HTTP</th><th>Title</th><th>Location signals</th><th>Service signals</th><th>Inlinks</th></tr></thead><tbody>{pages}</tbody></table></div></section>
    <footer>Deterministic analysis · No ranking prediction · <a href="audit.json">JSON</a> · <a href="findings.csv">Findings CSV</a> · <a href="matrix.csv">Coverage CSV</a></footer></main><script>
    const level=document.getElementById('level'),query=document.getElementById('search');function filter(){{document.querySelectorAll('#findings tbody tr').forEach(row=>{{row.hidden=Boolean((level.value&&row.dataset.severity!==level.value)||!row.textContent.toLowerCase().includes(query.value.toLowerCase()));}})}}level.addEventListener('change',filter);query.addEventListener('input',filter);
    </script></body></html>"""
