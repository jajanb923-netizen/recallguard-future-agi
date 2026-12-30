"""Zero-dependency web demo: python3 app.py  ->  http://localhost:8000
New session = same user id, fresh chat: memory persists in SQLite."""
import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from recallguard.agent import RecallGuard

agent = RecallGuard(os.environ.get("RECALLGUARD_DB", "recallguard.db"))
PAGE = """<!doctype html><meta charset=utf-8><title>RecallGuard</title>
<style>body{font-family:system-ui;max-width:720px;margin:40px auto;padding:0 16px;background:#0b0b12;color:#eee}
#log div{margin:8px 0;padding:10px 14px;border-radius:12px;background:#1a1a28}.me{background:#3b2d6b!important;text-align:right}
input,button{padding:12px;border-radius:10px;border:1px solid #444;background:#151522;color:#eee}input{width:75%}
small{color:#9a9ab0}</style>
<h1>🧠 RecallGuard</h1><p>An agent that remembers, updates, and provably forgets.
Try: <i>My name is Hendrik. I live in Tangerang.</i> → <b>New chat</b> → <i>Where do I live?</i> →
<i>I moved to Jakarta</i> → <i>Forget my city</i> → <i>Where do I live?</i></p>
<p><small>User id (same id = same memory across chats):</small>
<input id=u value=judge-1 style="width:160px"> <button onclick="log.innerHTML=''">New chat</button></p>
<div id=log></div><p><input id=m placeholder="Talk to RecallGuard…" onkeydown="if(event.key=='Enter')send()">
<button onclick=send()>Send</button></p><pre id=facts></pre>
<script>const log=document.getElementById('log');
async function send(){const m=document.getElementById('m');if(!m.value)return;
log.innerHTML+='<div class=me>'+m.value+'</div>';
const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},
body:JSON.stringify({user:document.getElementById('u').value,message:m.value})});m.value='';
const d=await r.json();log.innerHTML+='<div>'+d.text+' <small>['+d.action+']</small></div>';
document.getElementById('facts').textContent='Memory: '+JSON.stringify(d.facts,null,1);}</script>"""

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self._send(PAGE.encode(), "text/html")
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        d = json.loads(self.rfile.read(n) or b"{}")
        r = agent.chat(d.get("user", "judge-1"), d.get("message", ""))
        self._send(json.dumps({"text": r.text, "action": r.action, "facts": r.facts}).encode(), "application/json")
    def _send(self, body, ct):
        self.send_response(200); self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"RecallGuard on http://localhost:{port}")
    HTTPServer(("0.0.0.0", port), H).serve_forever()
