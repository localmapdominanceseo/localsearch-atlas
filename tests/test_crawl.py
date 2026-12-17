import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from atlas.crawl import crawl

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        content="text/html"
        status=200
        if self.path=="/robots.txt":
            content="text/plain"; body="User-agent: *\nDisallow: /blocked/"
        elif self.path=="/sitemap.xml":
            content="application/xml"; body=f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>http://127.0.0.1:{self.server.server_port}/extra/</loc></url></urlset>'
        elif self.path=="/":
            body='<html><head><title>Home</title></head><body><a href="/blocked/">blocked</a><a href="/redirect/">redirect</a><a href="https://outside.invalid/">outside</a></body></html>'
        elif self.path=="/redirect/":
            status=301; body=""
        elif self.path=="/target/":
            body='<title>Target</title><meta name="robots" content="noindex">'
        elif self.path=="/extra/":
            body='<title>Extra</title>'
        else:
            status=404;body="not found"
        self.send_response(status)
        self.send_header("Content-Type",content)
        if status==301:self.send_header("Location","/target/")
        self.end_headers()
        self.wfile.write(body.encode())

class CrawlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.worker=Thread(target=cls.server.serve_forever,daemon=True)
        cls.worker.start()
        cls.root=f"http://127.0.0.1:{cls.server.server_port}/"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def test_robots_sitemap_redirect_and_origin(self):
        pages,complete=crawl(self.root,max_pages=12,delay=.1)
        by_url={p.url:p for p in pages}
        self.assertTrue(by_url[self.root+"blocked/"].blocked)
        self.assertEqual(by_url[self.root+"redirect/"].status,301)
        self.assertFalse(by_url[self.root+"target/"].indexable)
        self.assertIn(self.root+"extra/",by_url)
        self.assertTrue(all(url.startswith(self.root) for url in by_url))
        self.assertFalse(complete)

    def test_page_limit(self):
        pages,complete=crawl(self.root,max_pages=1,delay=.1)
        self.assertEqual(len(pages),1)
        self.assertFalse(complete)

    def test_invalid_scheme(self):
        with self.assertRaises(ValueError):crawl("file:///etc/passwd")

if __name__=="__main__":unittest.main()
