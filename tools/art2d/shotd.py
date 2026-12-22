"""Local-only receiver: POST a PNG to http://127.0.0.1:5198/<name> → work/shots/art2d_<name>.png"""
import http.server,os,re
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../work/shots')
class H(http.server.BaseHTTPRequestHandler):
    def _h(s,c=200): s.send_response(c); s.send_header('Access-Control-Allow-Origin','http://localhost:5173'); s.send_header('Access-Control-Allow-Headers','*'); s.end_headers()
    def do_OPTIONS(s): s._h()
    def do_POST(s):
        n=re.sub(r'[^\w-]','',s.path)[:40]; b=s.rfile.read(min(int(s.headers['Content-Length']),30_000_000)); ok=b[:4]==b'\x89PNG'
        if ok: open(f'{D}/art2d_{n}.png','wb').write(b)
        s._h(200 if ok else 400); s.wfile.write(n.encode())
    def log_message(s,*a): pass
http.server.HTTPServer(('127.0.0.1',5198),H).serve_forever()
