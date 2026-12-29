import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from api.routes.ingestion import download_pdf

BODY = b"%PDF-1.4 " + b"x" * 200_000


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/book.pdf")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY)

    def log_message(self, *_):
        pass


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr("api.routes.ingestion.is_allowed_url", lambda _url: True)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


async def test_download_follows_redirects_and_streams_the_whole_file(server, tmp_path):
    target = tmp_path / "book.pdf"
    await download_pdf(f"{server}/redirect", str(target))
    assert target.read_bytes() == BODY
