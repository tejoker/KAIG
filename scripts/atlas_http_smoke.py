"""
Smoke-test the Atlas HTTP API on an ephemeral local port.

This starts the stdlib server in-process, calls representative endpoints, and
shuts it down. It is safe for CI and does not require external network access.
"""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import HTTPServer

try:
    from scripts.atlas import AtlasHandler
except ImportError:  # pragma: no cover - supports `python scripts/atlas_http_smoke.py`
    from atlas import AtlasHandler  # type: ignore


ENDPOINTS = [
    "/health",
    "/questions",
    "/openapi.json",
    "/core",
    "/models?claimed_only=true&limit=2",
    "/components?type=attention&limit=2",
    "/evidence?model=LLaMA-3&component=rope",
    "/component?uid=rope",
    "/compare?base=LLaMA-2&target=LLaMA-3",
    "/benchmark-risk",
    "/sources?packet=deepseek-coder-v2",
    "/curation-prompt?packet=deepseek-coder-v2",
    "/demo",
]


class QuietAtlasHandler(AtlasHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def fetch_json(base_url: str, endpoint: str) -> object:
    with urllib.request.urlopen(base_url + endpoint, timeout=10) as response:
        if response.status != 200:
            raise RuntimeError(f"{endpoint} returned HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    server = HTTPServer(("127.0.0.1", 0), QuietAtlasHandler)
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base_url = f"http://{host}:{port}"
        for endpoint in ENDPOINTS:
            payload = fetch_json(base_url, endpoint)
            if payload in ({}, []):
                raise RuntimeError(f"{endpoint} returned empty payload")
    finally:
        server.shutdown()
        thread.join(timeout=10)
        server.server_close()

    print(f"OK — {len(ENDPOINTS)} Atlas HTTP endpoint(s) smoke-tested.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
