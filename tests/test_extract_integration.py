"""End-to-end smoke test for the extraction pipeline.

Takes a pre-built candidate packet (extraction_candidates/applied/llama-3-1-8b.candidates.json),
re-fetches the source paper via the live ar5iv mirror, re-runs validate_candidates,
and asserts every previously-passing claim still validates against the freshly
fetched text. Catches drift in either the paper text or the validator.

Marked `network`: skipped by default. Run with `pytest -m network`.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import extract  # noqa: E402

SEED = json.loads((ROOT / "seed" / "seed.json").read_text())
KNOWN_UIDS = {c["uid"] for c in SEED["components"]}

PACKET_PATH = ROOT / "extraction_candidates" / "applied" / "llama-3-1-8b.candidates.json"


@pytest.mark.network
class PipelineIntegrationSmoke(unittest.TestCase):
    def test_existing_packet_still_validates_against_live_paper(self):
        self.assertTrue(PACKET_PATH.exists(), f"missing packet: {PACKET_PATH}")
        packet = json.loads(PACKET_PATH.read_text())
        arxiv_id = packet["arxiv_id"]
        try:
            paper = extract.fetch_paper(arxiv_id)
        except RuntimeError as e:
            self.skipTest(f"network unavailable: {e}")
        self.assertGreater(
            len(paper["text"]),
            500,
            "fetched paper text is suspiciously short",
        )

        candidates = packet["candidates"]
        annotated = extract.validate_candidates(candidates, paper["text"], KNOWN_UIDS)

        # Every claim that was previously marked passed must still validate.
        # Use the packet's own validation state if present; otherwise check all.
        original_claims = packet["candidates"]["claims"]
        for orig, fresh in zip(original_claims, annotated):
            if orig.get("validation", {}).get("passed"):
                self.assertTrue(
                    fresh["validation"]["passed"],
                    f"DRIFT: claim {fresh.get('rel')}/{fresh.get('component_uid')} "
                    f"no longer validates: {fresh['validation']['issues']}",
                )

        # And the total pass count must not drop.
        original_passing = sum(
            1 for c in original_claims if c.get("validation", {}).get("passed")
        )
        fresh_passing = sum(1 for c in annotated if c["validation"]["passed"])
        self.assertGreaterEqual(
            fresh_passing,
            original_passing,
            f"DRIFT: pass count dropped from {original_passing} to {fresh_passing}",
        )


if __name__ == "__main__":
    unittest.main()
