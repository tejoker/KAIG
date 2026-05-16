"""Golden eval harness for the extraction pipeline.

Two layers:
1. Offline (default): mock fetch_paper to return a pre-built fixture, call the
   prompt builder, and verify the prompt contains the expected vocab + text
   markers + at least one expected ground-truth quote.
2. Network (marker `network`, skip by default): call the real Claude API with
   a small token budget, parse its JSON, and check at least one returned quote
   validates against the fixture text. Skips cleanly when ANTHROPIC_API_KEY is
   absent.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import extract  # noqa: E402

FIX_DIR = ROOT / "tests" / "fixtures" / "golden_papers"
SEED = json.loads((ROOT / "seed" / "seed.json").read_text())

GOLDEN_IDS = ["2307.09288", "2401.04088", "2402.00838"]


def _load_fixture(arxiv_id: str) -> tuple[str, dict]:
    text = (FIX_DIR / f"{arxiv_id}.txt").read_text()
    expected = json.loads((FIX_DIR / f"{arxiv_id}.expected.json").read_text())
    return text, expected


def _components_for_seed() -> list[dict]:
    return [
        {"uid": c["uid"], "name": c["name"], "type": c["type"]}
        for c in SEED["components"]
    ]


# --------------------------------------------- offline: prompt-builder driven

class GoldenPromptOfflineTests(unittest.TestCase):
    """Verify fixtures are well-formed and the prompt builder produces a
    well-shaped extraction prompt when fed each golden paper text."""

    def test_all_fixtures_present(self):
        for aid in GOLDEN_IDS:
            self.assertTrue((FIX_DIR / f"{aid}.txt").exists(), f"missing {aid}.txt")
            self.assertTrue(
                (FIX_DIR / f"{aid}.expected.json").exists(),
                f"missing {aid}.expected.json",
            )

    def test_expected_quotes_present_in_fixture_text(self):
        """Self-consistency: every ground-truth quote MUST validate against
        the fixture text via quote_in_text (whitespace-normalized substring).
        """
        for aid in GOLDEN_IDS:
            text, expected = _load_fixture(aid)
            self.assertGreater(len(text), 500, f"fixture {aid}.txt is too small")
            claims = expected["expected_claims"]
            self.assertGreater(len(claims), 0, f"no expected claims for {aid}")
            for c in claims:
                self.assertTrue(
                    extract.quote_in_text(c["full_quote"], text),
                    f"quote for {aid} not in fixture: {c['full_quote'][:80]}",
                )

    def test_prompt_built_against_fixture_contains_markers_and_vocab(self):
        components = _components_for_seed()
        component_uids = {c["uid"] for c in components}

        for aid in GOLDEN_IDS:
            text, expected = _load_fixture(aid)
            # Mock fetch_paper so the offline test mirrors the live pipeline path.
            with mock.patch(
                "scripts.extract.fetch_paper",
                return_value={
                    "source": expected.get("paper_source", "ar5iv HTML"),
                    "url": f"https://ar5iv.labs.arxiv.org/html/{aid}",
                    "text": text,
                },
            ):
                paper = extract.fetch_paper(aid)

            prompt = extract.build_user_prompt(
                model_name=expected["expected_claims"][0]["model"],
                arxiv_id=aid,
                paper_source=paper["source"],
                paper_text=paper["text"],
                components=components,
            )

            # Required markers
            self.assertIn("<<<PAPER>>>", prompt)
            self.assertIn("<<<END>>>", prompt)
            self.assertIn(aid, prompt)

            # Vocab block contains the component uids actually referenced by the
            # ground-truth claims for this paper.
            referenced_uids = {c["component_uid"] for c in expected["expected_claims"]}
            for uid in referenced_uids:
                self.assertIn(uid, component_uids, f"unknown uid {uid} in fixture")
                self.assertIn(uid, prompt, f"prompt missing uid {uid}")

            # At least the first expected quote is verbatim in the paper section
            first = expected["expected_claims"][0]["full_quote"]
            paper_block = prompt.split("<<<PAPER>>>", 1)[1].split("<<<END>>>", 1)[0]
            self.assertTrue(
                extract.quote_in_text(first, paper_block),
                f"first ground-truth quote not in prompt paper block for {aid}",
            )

    def test_validate_candidates_passes_synthetic_ground_truth(self):
        """If we synthesize a candidate JSON from the ground-truth claims, every
        claim must pass validate_candidates against the fixture text."""
        known_uids = {c["uid"] for c in SEED["components"]}
        for aid in GOLDEN_IDS:
            text, expected = _load_fixture(aid)
            synth = {
                "claims": [
                    {
                        "rel": c["rel"],
                        "component_uid": c["component_uid"],
                        "proposed_new_component": False,
                        "section": "Section 1",
                        "quote": c["full_quote"],
                    }
                    for c in expected["expected_claims"]
                ]
            }
            out = extract.validate_candidates(synth, text, known_uids)
            for claim in out:
                self.assertTrue(
                    claim["validation"]["passed"],
                    f"{aid} claim validation failed: {claim['validation']['issues']}",
                )


# ---------------------------------------------------- network: real Claude API

@pytest.mark.network
class GoldenClaudeNetworkTests(unittest.TestCase):
    """Exercise the real Claude API against a golden fixture. Skipped when
    ANTHROPIC_API_KEY is absent. Allowed to be skipped in CI."""

    def setUp(self):
        api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            self.skipTest("ANTHROPIC_API_KEY not set; skipping live Claude eval.")
        try:
            import anthropic  # noqa: F401
        except ImportError:
            self.skipTest("anthropic SDK not installed.")
        self.api_key = api_key

    def test_claude_returns_at_least_one_validating_quote(self):
        aid = "2307.09288"
        text, expected = _load_fixture(aid)
        components = _components_for_seed()
        known_uids = {c["uid"] for c in components}

        # Trim text to keep token cost small.
        trimmed = text[:30_000]
        prompt = extract.build_user_prompt(
            model_name="LLaMA-2",
            arxiv_id=aid,
            paper_source="ar5iv HTML (golden fixture)",
            paper_text=trimmed,
            components=components,
        )

        # Use whatever default model is configured; keep max_tokens modest.
        original_max = extract.MAX_OUTPUT_TOKENS
        try:
            extract.MAX_OUTPUT_TOKENS = 2000
            candidates = extract.call_claude(
                api_key=self.api_key,
                model=extract.DEFAULT_MODEL,
                system=extract.EXTRACTION_SYSTEM,
                user=prompt,
            )
        finally:
            extract.MAX_OUTPUT_TOKENS = original_max

        self.assertIn("claims", candidates)
        claims = candidates.get("claims", [])
        self.assertGreater(len(claims), 0, "Claude returned no claims")
        annotated = extract.validate_candidates(candidates, trimmed, known_uids)
        passing = [c for c in annotated if c["validation"]["passed"]]
        self.assertGreater(
            len(passing),
            0,
            f"No live Claude claim validated. Issues: {[c['validation']['issues'] for c in annotated[:3]]}",
        )


if __name__ == "__main__":
    unittest.main()
