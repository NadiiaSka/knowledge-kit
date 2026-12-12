"""Start the web server: python -m kit [--config config.json] [--port 8000]"""

from __future__ import annotations

import argparse
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from kit.app import App, Request
from kit.config import load_config
from kit.core import library

MAX_FORM_BYTES = 5_000_000


def first_values(raw: str) -> dict[str, str]:
    return {key: values[0] for key, values in parse_qs(raw, keep_blank_values=True).items()}


def make_handler(app: App, config):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.respond("GET")

        def do_POST(self):
            self.respond("POST")

        def respond(self, method: str):
            url = urlsplit(self.path)
            form = {}
            if method == "POST":
                length = min(int(self.headers.get("Content-Length") or 0), MAX_FORM_BYTES)
                form = first_values(self.rfile.read(length).decode("utf-8", "replace"))
            request = Request(method=method, path=url.path, query=first_values(url.query), form=form, config=config)
            response = app.dispatch(request)
            body = response.body.encode("utf-8") if isinstance(response.body, str) else response.body
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(body)))
            for name, value in response.headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

    return Handler


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m kit", description="Start Knowledge Kit.")
    parser.add_argument("--config", default="config.json", help="the configuration file")
    parser.add_argument("--port", type=int, help="the web server port (default: from the configuration)")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    library.ensure_citations(config)
    port = args.port or config.port
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(App(), config))
    except OSError as error:
        print(f"Cannot start on port {port}: {error}. Try another port: python -m kit --port 8001")
        return 1
    print(f"Knowledge Kit is at http://localhost:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
