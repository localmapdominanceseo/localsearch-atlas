import argparse
import json
from pathlib import Path
from .core import audit,validate_config
from .crawl import crawl,load_fixture
from .report import write_report

def main(argv=None):
    parser=argparse.ArgumentParser(description="Evidence-first LocalSearch Atlas")
    sub=parser.add_subparsers(dest="mode",required=True)
    for mode in ("crawl","fixture"):
        p=sub.add_parser(mode)
        p.add_argument("target",help="Website URL or local HTML fixture directory")
        p.add_argument("--config",required=True,help="JSON configuration")
        p.add_argument("--out",default="atlas-report")
        p.add_argument("--fail-on-high",action="store_true")
        if mode=="crawl":
            p.add_argument("--max-pages",type=int,default=100)
            p.add_argument("--delay",type=float,default=.25)
        else:p.add_argument("--base",default="https://example.test/")
    args=parser.parse_args(argv)
    try:
        config=validate_config(json.loads(Path(args.config).read_text(encoding="utf-8")))
        if args.mode=="crawl":
            pages,complete=crawl(args.target,args.max_pages,args.delay)
            source=args.target
        else:
            pages=load_fixture(Path(args.target),args.base)
            if not pages:raise ValueError("Fixture contains no HTML files")
            complete=False
            source="Local HTML fixture (synthetic/demo)"
        report=audit(pages,config,complete,source)
        write_report(report,args.out)
        print(json.dumps(report["summary"],indent=2))
        print(f"Report: {Path(args.out)/'index.html'}")
        return int(args.fail_on_high and bool(report["summary"]["high_findings"]))
    except (ValueError,OSError) as exc:
        parser.exit(2,f"Atlas: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
