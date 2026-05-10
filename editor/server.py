"""
Tiny local editor for analysis/data/songs.json.

Run from analysis/notebooks/editor/:
    python3 server.py

Then open http://localhost:8765 in a browser.

Endpoints:
    GET  /                -> index.html
    GET  /api/list        -> [{idx, song_id, year, country, artist, song, modified}, ...]
    GET  /api/song/<idx>  -> full record at array index <idx>
    PUT  /api/song/<idx>  -> update record (body = partial JSON with fields to patch)
"""
import json
import os
import sys
import threading
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE      = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.normpath(os.path.join(HERE, "..", "..", "data", "songs.json"))
HTML_PATH = os.path.join(HERE, "index.html")
PORT      = 8765

EDITABLE_PRIMARY = {"lyrics_original", "lyrics_en"}
EDITABLE_EXTRA   = {"song", "artist", "language", "country", "year",
                    "place", "score", "host_country", "host_city", "detected_lang"}
EDITABLE_ALL     = EDITABLE_PRIMARY | EDITABLE_EXTRA

_lock = threading.Lock()


def load_songs():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_songs_atomic(songs):
    # Write to temp file in same dir, then rename — avoids half-written files.
    d = os.path.dirname(DATA_PATH)
    fd, tmp = tempfile.mkstemp(prefix=".songs.", suffix=".json", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(songs, f, ensure_ascii=False, indent=2)
        os.replace(tmp, DATA_PATH)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path, content_type):
        with open(path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _not_found(self):
        self.send_response(404)
        self.end_headers()
        self.wfile.write(b"not found")

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._send_file(HTML_PATH, "text/html; charset=utf-8")
        if path == "/api/list":
            with _lock:
                songs = load_songs()
            summary = [{
                "idx": i,
                "song_id": s.get("song_id"),
                "year": s.get("year"),
                "country": s.get("country"),
                "artist": s.get("artist"),
                "song": s.get("song"),
                "language": s.get("language"),
                "modified": bool(s.get("_modified")),
            } for i, s in enumerate(songs)]
            return self._send_json(200, summary)
        if path.startswith("/api/song/"):
            try:
                idx = int(path.rsplit("/", 1)[1])
            except ValueError:
                return self._not_found()
            with _lock:
                songs = load_songs()
            if idx < 0 or idx >= len(songs):
                return self._not_found()
            return self._send_json(200, songs[idx])
        return self._not_found()

    def do_PUT(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/song/"):
            return self._not_found()
        try:
            idx = int(path.rsplit("/", 1)[1])
        except ValueError:
            return self._not_found()
        length = int(self.headers.get("Content-Length", "0"))
        try:
            patch = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            return self._send_json(400, {"error": f"bad JSON: {e}"})
        if not isinstance(patch, dict):
            return self._send_json(400, {"error": "body must be object"})

        unknown = set(patch) - EDITABLE_ALL
        if unknown:
            return self._send_json(400, {"error": f"fields not editable: {sorted(unknown)}"})

        with _lock:
            songs = load_songs()
            if idx < 0 or idx >= len(songs):
                return self._not_found()
            for k, v in patch.items():
                songs[idx][k] = v
            songs[idx]["_modified"] = True
            save_songs_atomic(songs)
            updated = songs[idx]
        return self._send_json(200, updated)

    def log_message(self, fmt, *args):
        sys.stderr.write("[editor] " + (fmt % args) + "\n")


def main():
    if not os.path.exists(DATA_PATH):
        print(f"ERROR: {DATA_PATH} not found. Run GS-00-build-db.ipynb first.", file=sys.stderr)
        sys.exit(1)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Editing {DATA_PATH}")
    print(f"Open http://localhost:{PORT}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
