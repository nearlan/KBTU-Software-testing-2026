import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WORKERS = int(os.environ.get("WORKERS", 5))
WORK_LIST = float(os.environ.get("WORK_LIST", 0.05))
WORK_VIEW = float(os.environ.get("WORK_VIEW", 0.03))
WORK_SEARCH = float(os.environ.get("WORK_SEARCH", 0.20))
PORT = int(os.environ.get("PORT", 8000))

gate = threading.Semaphore(WORKERS)

ROUTES = [
    (re.compile(r"^/items/?$"), WORK_LIST),
    (re.compile(r"^/items/\d+/?$"), WORK_VIEW),
    (re.compile(r"^/search/?$"), WORK_SEARCH),
]


def service_time(path):
    path = path.split("?", 1)[0]
    for pattern, seconds in ROUTES:
        if pattern.match(path):
            return seconds
    return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        seconds = service_time(self.path)
        if seconds is None:
            self._reply(404, {"ok": False, "error": "not found"})
            return
        with gate:
            time.sleep(seconds)
            self._reply(200, {"ok": True, "path": self.path})

    def _reply(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"listening on http://127.0.0.1:{PORT}")
    print(f"workers={WORKERS} list={WORK_LIST}s view={WORK_VIEW}s search={WORK_SEARCH}s")
    print(f"capacity for one endpoint alone: list {WORKERS / WORK_LIST:.0f}, "
          f"view {WORKERS / WORK_VIEW:.0f}, search {WORKERS / WORK_SEARCH:.0f} req/s")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
