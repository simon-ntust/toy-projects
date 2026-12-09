"""Command line and local browser interface."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .answer import generate
from .core import DEFAULT_DB, build_embeddings, evaluate, ingest, search

HTML = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Buffett-style Letter Chatbot</title><style>
body{font:16px/1.5 system-ui,sans-serif;max-width:850px;margin:3rem auto;padding:0 1rem;color:#172026;background:#fafbf9}
h1{font-size:2rem}input{box-sizing:border-box;width:100%;padding:.9rem;font:inherit}button{padding:.7rem 1rem;margin-top:.6rem;background:#174a38;color:white;border:0;cursor:pointer}
article{background:white;padding:1rem;margin:1rem 0;border:1px solid #d9e0d9;border-radius:6px}small{color:#53635a}
a{color:#135b45}pre{white-space:pre-wrap;font:inherit}#status{margin-top:1rem}
</style><h1>Buffett-style Letter Chatbot</h1><p>An AI simulation speaking in a Buffett-like voice, grounded in shareholder letters. It is not Warren Buffett and does not provide investment advice.</p>
<form id="form"><label for="q">Ask a question</label><input id="q" placeholder="How do you think about return on equity?" required maxlength="2000"><button>Ask</button></form>
<p id="status" role="status"></p><section id="answer"></section><h2>Retrieved evidence</h2><section id="sources"></section>
<script>
const form=document.getElementById('form'),status=document.getElementById('status'),sources=document.getElementById('sources'),answer=document.getElementById('answer');
form.addEventListener('submit',async e=>{e.preventDefault();status.textContent='Searching…';sources.replaceChildren();answer.replaceChildren();
try {const response=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:document.getElementById('q').value})});
const data=await response.json();if(!response.ok)throw Error(data.error||'Search failed');status.textContent=data.warning||'';
if(data.answer){const box=document.createElement('article');box.textContent=data.answer;answer.append(box)}
for(const c of data.sources){const box=document.createElement('article'),heading=document.createElement('strong'),link=document.createElement('a'),txt=document.createElement('p');
heading.textContent=`[${c.id}] ${c.year} letter, compiled lines ${c.start_line}–${c.end_line}`;
link.href=c.url;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Check original Berkshire letter';txt.textContent=c.text;
box.append(heading,document.createElement('br'),link,txt);sources.append(box)}}catch(err){status.textContent=err.message}});
</script></html>"""


def serve(db: Path, mode: str, port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/":
                self.send_error(404); return
            data = HTML.encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

        def do_POST(self):
            if self.path != "/api/chat":
                self.send_error(404); return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > 10000:
                    raise ValueError("Request must be between 1 and 10,000 bytes")
                question = json.loads(self.rfile.read(length))["question"]
                if not isinstance(question, str) or not question.strip() or len(question) > 2000:
                    raise ValueError("Question must contain 1–2000 characters")
                chunks = search(question, db, mode)
                reply, warning = generate(question, chunks)
                result = {"answer": reply, "warning": warning,
                          "sources": [c.__dict__ for c in chunks]}
                status = 200
            except (ValueError, KeyError, json.JSONDecodeError) as exc:
                result = {"error": str(exc)}; status = 400
            except Exception as exc:
                result = {"error": f"Server error: {type(exc).__name__}: {exc}"}; status = 500
            data = json.dumps(result).encode()
            self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Open http://127.0.0.1:{port} (mode={mode})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


def main() -> None:
    p = argparse.ArgumentParser(description="Berkshire letter RAG lab")
    sub = p.add_subparsers(dest="command", required=True)
    def common(sp):
        sp.add_argument("--db", type=Path, default=DEFAULT_DB)
    def search_options(sp):
        common(sp); sp.add_argument("--mode", choices=["bm25", "dense", "hybrid"], default="bm25")
        sp.add_argument("--top-k", type=int, default=5)
    i = sub.add_parser("ingest"); common(i); i.add_argument("--corpus", required=True, type=Path)
    i.add_argument("--chunk-lines", type=int, default=42); i.add_argument("--overlap-lines", type=int, default=8)
    e = sub.add_parser("embed"); common(e); e.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
    q = sub.add_parser("search"); search_options(q); q.add_argument("question")
    v = sub.add_parser("eval"); search_options(v); v.add_argument("--gold", required=True, type=Path)
    w = sub.add_parser("serve"); common(w); w.add_argument("--mode", choices=["bm25", "dense", "hybrid"], default="bm25")
    w.add_argument("--port", type=int, default=8000)
    args = p.parse_args()
    if args.command == "ingest":
        print(f"Indexed {ingest(args.corpus, args.db, args.chunk_lines, args.overlap_lines)} chunks")
    elif args.command == "embed":
        print(f"Embedded {build_embeddings(args.db, model_name=args.model)} chunks")
    elif args.command == "search":
        for c in search(args.question, args.db, args.mode, args.top_k):
            print(f"[{c.id}] {c.url}\n{c.text[:700]}\n")
    elif args.command == "eval":
        print(json.dumps(evaluate(args.gold, args.db, args.mode, args.top_k), indent=2))
    elif args.command == "serve":
        serve(args.db, args.mode, args.port)


if __name__ == "__main__":
    main()

