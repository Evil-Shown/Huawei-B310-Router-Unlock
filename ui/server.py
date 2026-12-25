#!/usr/bin/env python3
"""Local server for the custom B310 dashboard.

Serves index.html and proxies /api/* to the router (default 192.168.8.1), because
browsers block a local page from calling the router directly (CORS).
Read-only: only GET requests to /api/ are forwarded. Nothing is written to the router.

Run:  python server.py            then open http://localhost:8080
"""
import http.server
import socketserver
import urllib.request
import pathlib
import sys

ROUTER = sys.argv[1] if len(sys.argv) > 1 else "192.168.8.1"
PORT = 8080
HERE = pathlib.Path(__file__).parent
# Only these read-only endpoints are proxied.
ALLOWED = (
    "/api/monitoring/status",
    "/api/monitoring/traffic-statistics",
    "/api/monitoring/month_statistics",
    "/api/device/signal",
    "/api/device/information",
    "/api/net/current-plmn",
    "/api/wlan/host-list",
)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(HERE), **k)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/api/"):
            if path not in ALLOWED:
                self.send_error(403, "endpoint not allowed")
                return
            try:
                req = urllib.request.Request(f"http://{ROUTER}{path}", headers={"Cookie": "SessionID="})
                with urllib.request.urlopen(req, timeout=4) as r:
                    body = r.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/xml; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:  # router unreachable etc.
                self.send_error(502, f"router error: {e}")
            return
        super().do_GET()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Handler) as s:
        print(f"Dashboard: http://localhost:{PORT}  (router {ROUTER})")
        s.serve_forever()
