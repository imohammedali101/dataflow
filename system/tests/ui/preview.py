"""Shows the admin page with made-up data, without Docker: python preview.py, then open http://127.0.0.1:8899
Serves the real page files and adds mock.js before app.js. Only this computer can reach it."""
import http.server, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
WEB = HERE.parents[1] / 'gateway' / 'web'
TYPES = {'.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2'}
FILES = {'/' + p.name: p for p in WEB.iterdir() if p.suffix in TYPES}
FILES['/mock.js'] = HERE / 'mock.js'
FILES['/'] = WEB / 'index.html'


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = FILES.get(self.path.split('?')[0])
        if not path:
            return self.send_error(404)
        data = path.read_bytes()
        if path.name == 'index.html':
            data = data.replace(b'<script src="app.js"', b'<script src="mock.js" defer></script>\n<script src="app.js"')
        self.send_response(200)
        self.send_header('Content-Type', TYPES[path.suffix] + ('' if path.suffix == '.woff2' else '; charset=utf-8'))
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        # The same strict rules the real service will send, so that the page is tested under them.
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1]) if len(sys.argv) > 1 else 8899), Page).serve_forever()
