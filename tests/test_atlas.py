import json
import tempfile
import unittest
from pathlib import Path
from atlas.core import parse_page, audit, mentions, validate_config
from atlas.crawl import load_fixture
from atlas.report import write_report, render

ROOT=Path(__file__).resolve().parents[1]
CONFIG=json.loads((ROOT/'examples/config.json').read_text())

class AtlasTests(unittest.TestCase):
    def demo(self):
        return audit(load_fixture(ROOT/'examples/site','https://example.test/'),CONFIG)

    def test_demo_summary(self):
        s=self.demo()['summary']
        self.assertEqual(s['pages'],5)
        self.assertEqual(s['covered'],2)
        self.assertEqual(s['review'],2)
        self.assertEqual(s['not_observed'],1)
        self.assertEqual(s['high_findings'],2)

    def test_boundaries(self):
        self.assertTrue(mentions('Roof-repair in Plano',['roof repair']))
        self.assertFalse(mentions('Planorama',['Plano']))

    def test_noindex_header(self):
        p=parse_page('https://example.test/','<html><head><meta name="robots" content="index"></head></html>',xrobots='googlebot: noindex')
        self.assertFalse(p.indexable)

    def test_noindex_meta(self):
        p=parse_page('https://example.test/','<meta name="googlebot" content="none">')
        self.assertFalse(p.indexable)

    def test_relative_canonical(self):
        p=parse_page('https://example.test/city/','<link rel="canonical" href="/city/">')
        self.assertEqual(p.canonical,['https://example.test/city/'])

    def test_schema_graph(self):
        p=parse_page('https://example.test/','<script type="application/ld+json">{"@graph":[{"@type":"LocalBusiness","name":"X"}]}</script>')
        self.assertEqual(p.entities[0]['name'],'X')

    def test_invalid_schema(self):
        p=parse_page('https://example.test/','<script type="application/ld+json">{broken}</script>')
        self.assertEqual(p.schema_errors,1)

    def test_non_declared_pair_not_generated(self):
        r=self.demo()
        self.assertNotIn(('Allen','Roof Inspection'),[(m['location'],m['service']) for m in r['matrix']])

    def test_coverage_missing_is_heuristic(self):
        r=self.demo()
        f=next(f for f in r['findings'] if f['code']=='COVERAGE_NOT_OBSERVED')
        self.assertEqual(f['confidence'],'heuristic')
        self.assertEqual(f['severity'],'review')

    def test_entity_mismatch(self):
        self.assertIn('ENTITY_PHONE_MISMATCH',{f['code'] for f in self.demo()['findings']})

    def test_orphan_is_heuristic(self):
        f=next(f for f in self.demo()['findings'] if f['code']=='NO_OBSERVED_INLINKS')
        self.assertEqual(f['confidence'],'heuristic')

    def test_duplicate_pair_validation(self):
        c={**CONFIG,'coverage':[CONFIG['coverage'][0]]*2}
        with self.assertRaises(ValueError):validate_config(c)

    def test_html_escape(self):
        r=self.demo()
        r['source']='<script>alert(1)</script>'
        self.assertIn('&lt;script&gt;',render(r))
        self.assertNotIn('<script>alert(1)</script>',render(r))

    def test_csv_formula_escape(self):
        r=self.demo()
        r['findings'][0]['evidence']='=1+1'
        with tempfile.TemporaryDirectory() as d:
            write_report(r,d)
            self.assertIn("'=1+1",(Path(d)/'findings.csv').read_text())

    def test_artifacts(self):
        with tempfile.TemporaryDirectory() as d:
            write_report(self.demo(),d)
            self.assertEqual({x.name for x in Path(d).iterdir()},{'audit.json','index.html','findings.csv','matrix.csv'})

    def test_similarity_heuristic(self):
        text=' '.join('term'+str(i) for i in range(45))
        a=parse_page('https://example.test/plano/','<title>Plano Roof Repair</title><body>'+text+'</body>')
        b=parse_page('https://example.test/frisco/','<title>Frisco Roof Repair</title><body>'+text+'</body>')
        f=next(x for x in audit([a,b],CONFIG)['findings'] if x['code']=='CONTENT_SIMILARITY')
        self.assertEqual(f['confidence'],'heuristic')

if __name__=='__main__':
    unittest.main()
