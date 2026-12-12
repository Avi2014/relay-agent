"""Loopback-only demo server by default. No external Python dependencies."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import threading
import traceback
from urllib.parse import urlsplit

from agent import ROLES
from planner import MODEL, configured
from sandbox.collections_app import dashboard, dial, LEDGER
from store import Store, Stale

STATIC = Path(__file__).parent / "web"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}


class Handler(BaseHTTPRequestHandler):
    def send(self, status, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_api(self, write):
        path = urlsplit(self.path).path
        db = self.server.db
        if not write:
            if path == "/favicon.ico":
                return self.send(204, b"", "image/x-icon")
            if path in FILES:
                name, mime = FILES[path]
                return self.send(200, (STATIC / name).read_bytes(), mime)
            if path == "/health":
                return self.send(200, {"ok": True})
        key = self.headers.get("Authorization", "")
        who = next((name for name, token in db.keys.items() if secrets.compare_digest(
            key.encode(), ("Bearer " + token).encode())), None)
        if not who:
            return self.send(401, {"error": "Enter a valid local access key."})
        if write and path == "/api/cases":
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 20000 or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a small JSON object.")
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError("Expected an object.")
            number = db.change(who, payload)
            db.tick()
            return self.send(200, {"id": number})
        if not write and path == "/api/cases":
            return self.send(200, {"who": who, "role": ROLES[who], "cases": db.list(who),
                                   "model": MODEL if db.use_model else "Local retrieval"})
        parts = path.strip("/").split("/")
        if not write and len(parts) >= 3 and parts[0] == "sandbox" and parts[2] in LEDGER:
            if parts[1] == "collections" and len(parts) == 3:
                return self.send(200, dashboard(parts[2]))
            if parts[1] == "dialer" and len(parts) == 4 and int(parts[3]) in range(24):
                return self.send(200, dial(parts[2], int(parts[3])))
        self.send(404, {"error": "Unknown endpoint."})

    def run_request(self, write):
        try:
            self.handle_api(write)
        except Stale as exc:
            self.send(409, {"error": str(exc)})
        except PermissionError as exc:
            self.send(403, {"error": str(exc)})
        except (ValueError, TypeError) as exc:
            self.send(400, {"error": str(exc)})
        except Exception:
            traceback.print_exc()
            self.send(500, {"error": "Operation interrupted. Check logs and refresh the case."})

    def do_GET(self):
        self.run_request(False)

    def do_POST(self):
        self.run_request(True)


def follow(db):
    while True:
        threading.Event().wait(10)
        try:
            db.tick()
        except Exception:
            traceback.print_exc()


if __name__ == "__main__":
    enabled = os.getenv("RELAY_AI") == "gemini" and configured()
    db = Store(os.getenv("RELAY_DATA", ".data"), enabled)
    host = os.getenv("RELAY_HOST", "127.0.0.1")
    port = int(os.getenv("RELAY_PORT", "18875"))
    server = ThreadingHTTPServer((host, port), Handler)
    server.db = db
    db.tick()
    threading.Thread(target=follow, args=(db,), daemon=True).start()
    print(f"Relay at http://127.0.0.1:{port} | access keys in {db.root / 'access.json'}", flush=True)
    server.serve_forever()
