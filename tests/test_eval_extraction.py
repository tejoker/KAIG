"""Unit tests for scripts/eval_extraction.py.

All offline. Patches extract.fetch_paper so no network call is made.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import eval_extraction  # noqa: E402
from scripts import extract  # noqa: E402


FAKE_PAPER_TEXT = (
    "Abstract. We present a model. "
    "§2.2 We apply pre-normalization using RMSNorm (Zhang and Sennrich, 2019). "
    "Llama 2 uses rotary positional embeddings (RoPE, Su et al. 2022). "
    "Llama 2 uses the SwiGLU activation function. "
    "We use the same tokenizer as Llama 1. "
    "AdamW optimizer (Loshchilov and Hutter, [2017]), with beta_1=0.9. "
    "§2 The primary architectural differences from Llama 1 include increased context length and grouped-query attention (GQA)."
)


def _fake_fetch_paper(arxiv_id: str) -> dict:
    return {
        "source": "ar5iv HTML",
        "url": f"https://ar5iv.labs.arxiv.org/html/{arxiv_id}",
        "text": FAKE_PAPER_TEXT,
    }


class ScorePaperTests(unittest.TestCase):
    def test_perfect_match(self):
        gold = [
            {"rel": "REUSES", "component_uid": "rope"},
            {"rel": "REUSES", "component_uid": "rms-norm"},
        ]
        extracted = [
            {"rel": "REUSES", "component_uid": "rope", "validation": {"passed": True}},
            {"rel": "REUSES", "component_uid": "rms-norm", "validation": {"passed": True}},
        ]
        m = eval_extraction.score_paper(extracted, gold)
        self.assertEqual(m["tp"], 2)
        self.assertEqual(m["fp"], [])
        self.assertEqual(m["fn"], [])
        self.assertEqual(m["precision"], 1.0)
        self.assertEqual(m["recall"], 1.0)
        self.assertEqual(m["f1"], 1.0)
        self.assertEqual(m["quote_fidelity"], 1.0)

    def test_partial_match_and_quote_fidelity(self):
        gold = [
            {"rel": "REUSES", "component_uid": "rope"},
            {"rel": "REUSES", "component_uid": "rms-norm"},
            {"rel": "REUSES", "component_uid": "swiglu-ffn"},
        ]
        extracted = [
            {"rel": "REUSES", "component_uid": "rope", "validation": {"passed": True}},
            {"rel": "REUSES", "component_uid": "rms-norm", "validation": {"passed": False}},
            {"rel": "INTRODUCES", "component_uid": "fake-component", "validation": {"passed": True}},
        ]
        m = eval_extraction.score_paper(extracted, gold)
        self.assertEqual(m["tp"], 2)  # rope, rms-norm
        self.assertEqual(m["fp"], [("INTRODUCES", "fake-component")])
        # swiglu-ffn missed
        self.assertIn(("REUSES", "swiglu-ffn"), m["fn"])
        self.assertAlmostEqual(m["precision"], 2 / 3, places=4)
        self.assertAlmostEqual(m["recall"], 2 / 3, places=4)
        # 2 of 3 extracted claims passed quote validation
        self.assertAlmostEqual(m["quote_fidelity"], 2 / 3, places=4)

    def test_empty_extracted(self):
        gold = [{"rel": "REUSES", "component_uid": "rope"}]
        m = eval_extraction.score_paper([], gold)
        self.assertEqual(m["tp"], 0)
        self.assertEqual(m["precision"], 0.0)
        self.assertEqual(m["recall"], 0.0)
        self.assertEqual(m["quote_fidelity"], 0.0)

    def test_duplicate_extracted_collapsed(self):
        # Paper has two GQA quotes (e.g. INTRODUCES + MODIFIES on same uid).
        # Set-based scoring collapses duplicates with same (rel, uid).
        gold = [{"rel": "INTRODUCES", "component_uid": "grouped-query-attention"}]
        extracted = [
            {"rel": "INTRODUCES", "component_uid": "grouped-query-attention", "validation": {"passed": True}},
            {"rel": "INTRODUCES", "component_uid": "grouped-query-attention", "validation": {"passed": True}},
        ]
        m = eval_extraction.score_paper(extracted, gold)
        self.assertEqual(m["n_extracted"], 2)
        self.assertEqual(m["n_extracted_unique"], 1)
        self.assertEqual(m["tp"], 1)
        self.assertEqual(m["precision"], 1.0)


class GroundTruthTests(unittest.TestCase):
    def test_llama2_has_expected_claims(self):
        seed = eval_extraction.load_seed()
        gold = eval_extraction.ground_truth_for(seed, "LLaMA-2")
        self.assertGreaterEqual(len(gold), 5)
        uids = {c["component_uid"] for c in gold}
        for must in {"rope", "rms-norm", "swiglu-ffn", "sentencepiece-bpe", "grouped-query-attention"}:
            self.assertIn(must, uids, f"missing {must} in seed gold for LLaMA-2")

    def test_unknown_model_returns_empty(self):
        seed = eval_extraction.load_seed()
        self.assertEqual(eval_extraction.ground_truth_for(seed, "does-not-exist"), [])


class WritePromptTests(unittest.TestCase):
    def test_write_prompt_for_creates_files_offline(self):
        seed = eval_extraction.load_seed()
        with mock.patch.object(extract, "fetch_paper", side_effect=_fake_fetch_paper):
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                paper = {"arxiv_id": "2307.09288", "model_name": "LLaMA-2", "slug": "2307.09288"}
                prompt_path = eval_extraction.write_prompt_for(paper, seed, out_dir=out)
                self.assertTrue(prompt_path.exists())
                body = prompt_path.read_text()
                self.assertIn("--- SYSTEM ---", body)
                self.assertIn("--- USER ---", body)
                self.assertIn("LLaMA-2", body)
                # paper text must be embedded
                self.assertIn("RMSNorm", body)
                # dry-run meta file
                meta = json.loads((out / "2307.09288.dry_run.json").read_text())
                self.assertEqual(meta["mode"], "dry_run")
                self.assertEqual(meta["arxiv_id"], "2307.09288")


class CliDryRunTests(unittest.TestCase):
    def test_cli_dry_run_single_paper(self):
        seed = eval_extraction.load_seed()
        with mock.patch.object(extract, "fetch_paper", side_effect=_fake_fetch_paper):
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "trial"
                report = Path(tmp) / "PIPELINE_TRIAL.md"
                code = eval_extraction.main([
                    "--paper", "2307.09288",
                    "--dry-run",
                    "--out-dir", str(out),
                    "--report-path", str(report),
                ])
                self.assertEqual(code, 0)
                self.assertTrue((out / "2307.09288.prompt.txt").exists())
                self.assertTrue(report.exists())
                report_body = report.read_text()
                self.assertIn("Real Anthropic API was NOT called", report_body)
                self.assertIn("LLaMA-2", report_body)

    def test_cli_unknown_paper_rejected(self):
        with self.assertRaises(SystemExit):
            eval_extraction.main(["--paper", "9999.99999", "--dry-run"])

    def test_cli_requires_mode(self):
        with self.assertRaises(SystemExit):
            eval_extraction.main(["--paper", "2307.09288"])

    def test_cli_apply_and_dry_run_mutually_exclusive(self):
        with self.assertRaises(SystemExit):
            eval_extraction.main(["--paper", "2307.09288", "--apply", "--dry-run"])


class ReportRenderTests(unittest.TestCase):
    def test_report_contains_mode_marker_for_apply(self):
        results = [{"paper": eval_extraction.TRIAL_PAPERS[0], "missing": True}]
        report = eval_extraction.render_report(
            results, mode="apply", model_id="claude-opus-4-5", generated_at="2026-05-17T00:00:00Z",
        )
        self.assertIn("Real Anthropic API was called", report)
        self.assertIn("claude-opus-4-5", report)

    def test_report_contains_mode_marker_for_dry_run(self):
        results = [{"paper": eval_extraction.TRIAL_PAPERS[0], "missing": True}]
        report = eval_extraction.render_report(
            results, mode="dry_run", model_id="claude-opus-4-5", generated_at="2026-05-17T00:00:00Z",
        )
        self.assertIn("Real Anthropic API was NOT called", report)


if __name__ == "__main__":
    unittest.main()
