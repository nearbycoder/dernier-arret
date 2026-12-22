"""tiny local sink: test page POSTs PNG strips to http://127.0.0.1:5207/<name>.png → work/shots/weapon_<name>.png"""
import http.server,re,os
class H(http.server.BaseHTTPRequestHandler):
    def _h(s,c): s.send_response(c); s.send_header('Access-Control-Allow-Origin','http://localhost:5173'); s.send_header('Access-Control-Allow-Headers','*'); s.send_header('Access-Control-Allow-Private-Network','true'); s.end_headers()
    def do_OPTIONS(s): s._h(204)
    def do_POST(s):
        m=re.fullmatch(r'/([a-z0-9_]{1,60})\.png',s.path); n=int(s.headers.get('Content-Length',0))
        if not m or n>40_000_000: s._h(400); return
        open(f'work/shots/weapon_{m[1]}.png','wb').write(s.rfile.read(n)); s._h(200); s.wfile.write(b'ok')
    def log_message(s,*a): pass
http.server.HTTPServer(('127.0.0.1',5207),H).serve_forever()
