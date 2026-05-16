"""Paper URL / arxiv-id resolution sanity tests.

Offline (default): every arxiv_id referenced from `models[].arxiv_id` or
`components[].introduced_in` must exist in `papers[]`.

Network (marker `network`, skip by default): every arxiv-format ID resolves
on arxiv.org (HTTP 200), and every non-arxiv paper with a `url` resolves
(HTTP 200/3xx). Run with `pytest -m network`.
"""

from __future__ import annotations

import json
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Reuse the canonical list of non-arxiv-format IDs (blog posts, model cards).
from scripts.validate_arxiv import KNOWN_NON_ARXIV  # noqa: E402

SEED = json.loads((ROOT / "seed" / "seed.json").read_text())

NETWORK_TIMEOUT = 15  # seconds


def _all_referenced_arxiv_ids() -> set[str]:
    ids: set[str] = set()
    for m in SEED["models"]:
        aid = m.get("arxiv_id")
        if aid:
            ids.add(aid)
    for c in SEED["components"]:
        intro = c.get("introduced_in")
        if intro:
            ids.add(intro)
    return ids


def _all_paper_ids() -> set[str]:
    return {p["arxiv_id"] for p in SEED["papers"] if p.get("arxiv_id")}


# ----------------------------------------------------------- offline tests

class PaperReferentialIntegrityTests(unittest.TestCase):
    def test_every_model_arxiv_id_exists_in_papers(self):
        paper_ids = _all_paper_ids()
        for m in SEED["models"]:
            aid = m.get("arxiv_id")
            if not aid:
                continue
            self.assertIn(
                aid,
                paper_ids,
                f"Model '{m['name']}' references arxiv_id={aid!r} not in papers[]",
            )

    def test_every_component_introduced_in_exists_in_papers(self):
        paper_ids = _all_paper_ids()
        for c in SEED["components"]:
            intro = c.get("introduced_in")
            if not intro:
                continue
            self.assertIn(
                intro,
                paper_ids,
                f"Component '{c['uid']}' references introduced_in={intro!r} not in papers[]",
            )

    def test_every_claim_arxiv_id_exists_in_papers(self):
        paper_ids = _all_paper_ids()
        for m in SEED["models"]:
            for claim in m.get("claims", []):
                aid = claim.get("arxiv_id")
                if not aid:
                    continue
                self.assertIn(
                    aid,
                    paper_ids,
                    f"Claim {claim.get('uid')!r} on {m['name']} references "
                    f"arxiv_id={aid!r} not in papers[]",
                )


# ----------------------------------------------------------- network tests

def _http_head_or_get(url: str, timeout: int = NETWORK_TIMEOUT) -> int:
    """Return HTTP status code. Treats 2xx/3xx as success."""
    req = urllib.request.Request(url, headers={"User-Agent": "kaig-test/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"connection error for {url}: {e}") from e


@pytest.mark.network
class ArxivIdsResolveTests(unittest.TestCase):
    def test_every_arxiv_format_id_resolves_on_arxiv_org(self):
        failures: list[str] = []
        for p in SEED["papers"]:
            aid = p.get("arxiv_id", "")
            if not aid or aid in KNOWN_NON_ARXIV:
                continue
            url = f"https://arxiv.org/abs/{aid}"
            try:
                code = _http_head_or_get(url)
            except RuntimeError as e:
                failures.append(f"{aid}: {e}")
                continue
            if code != 200:
                failures.append(f"{aid}: HTTP {code}")
        self.assertEqual(failures, [], f"{len(failures)} arxiv IDs failed to resolve")


@pytest.mark.network
class NonArxivPaperUrlsResolveTests(unittest.TestCase):
    def test_every_non_arxiv_paper_url_resolves(self):
        failures: list[str] = []
        for p in SEED["papers"]:
            aid = p.get("arxiv_id", "")
            if aid not in KNOWN_NON_ARXIV:
                continue
            url = p.get("url")
            if not url:
                failures.append(f"{aid}: no url field")
                continue
            try:
                code = _http_head_or_get(url)
            except RuntimeError as e:
                failures.append(f"{aid} ({url}): {e}")
                continue
            if not (200 <= code < 400):
                failures.append(f"{aid} ({url}): HTTP {code}")
        self.assertEqual(failures, [], f"{len(failures)} non-arxiv URLs failed")


if __name__ == "__main__":
    unittest.main()
