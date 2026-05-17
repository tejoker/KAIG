"""Unit tests for scripts/review.py (candidate-to-seed merge primitives)."""

from __future__ import annotations

import copy
import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import review  # noqa: E402


def _claim(
    rel: str = "REUSES",
    component_uid: str = "rope",
    quote: str = "rotary positional embeddings (RoPE)",
    section: str = "Section 2.2",
    passed: bool = True,
    decision: str = "accept",
    verified_by: str | None = None,
    confidence: str = "high",
):
    c = {
        "rel": rel,
        "component_uid": component_uid,
        "proposed_new_component": False,
        "section": section,
        "quote": quote,
        "confidence": confidence,
        "reasoning": "test claim",
        "validation": {"passed": passed, "issues": [] if passed else ["bad"]},
        "decision": decision,
    }
    if verified_by is not None:
        c["verified_by"] = verified_by
    return c


def _seed_with_model(model_name: str = "TestModel-7B", arxiv_id: str = "2307.09288"):
    return {
        "schema_version": "test",
        "components": [
            {"uid": "rope", "name": "RoPE", "type": "positional"},
            {"uid": "rms-norm", "name": "RMSNorm", "type": "normalization"},
            {"uid": "swiglu-ffn", "name": "SwiGLU", "type": "ffn"},
        ],
        "papers": [{"arxiv_id": arxiv_id, "title": "Test paper"}],
        "models": [
            {
                "name": model_name,
                "year": 2024,
                "org": "TestOrg",
                "arxiv_id": arxiv_id,
                "claims": [],
                "benchmark_protocols": [],
                "derives_from": [],
                "training_data": {},
            }
        ],
    }


# ----------------------------------------------------------- derive_uid

class DeriveUidTests(unittest.TestCase):
    def test_basic_uid_pattern(self):
        uid = review.derive_uid(
            "LLaMA-2",
            {"rel": "INTRODUCES", "component_uid": "grouped-query-attention"},
            taken=set(),
        )
        self.assertEqual(uid, "llama-2-introduces-grouped-query-attention")

    def test_rel_lowercased_and_model_slugified(self):
        uid = review.derive_uid(
            "LLaVA 1.5",
            {"rel": "REUSES", "component_uid": "rope"},
            taken=set(),
        )
        self.assertEqual(uid, "llava-1-5-reuses-rope")

    def test_collision_increments_suffix(self):
        taken = {"llama-2-reuses-rope"}
        uid = review.derive_uid(
            "LLaMA-2",
            {"rel": "REUSES", "component_uid": "rope"},
            taken=taken,
        )
        self.assertNotEqual(uid, "llama-2-reuses-rope")
        self.assertTrue(uid.startswith("llama-2-reuses-rope-"))
        # Add it to taken and request another: should bump further
        taken.add(uid)
        uid2 = review.derive_uid(
            "LLaMA-2",
            {"rel": "REUSES", "component_uid": "rope"},
            taken=taken,
        )
        self.assertNotIn(uid2, taken)

    def test_proposed_new_component_uses_new_token(self):
        uid = review.derive_uid(
            "X-Model",
            {"rel": "INTRODUCES", "component_uid": None},
            taken=set(),
        )
        self.assertEqual(uid, "x-model-introduces-new")


# ----------------------------------------------------- claim_to_seed_form

class ClaimToSeedFormTests(unittest.TestCase):
    def test_produces_correct_uid_pattern(self):
        out = review.claim_to_seed_form(
            "LLaMA-2",
            _claim(rel="INTRODUCES", component_uid="grouped-query-attention"),
            arxiv_id="2307.09288",
            taken_uids=set(),
        )
        self.assertEqual(out["uid"], "llama-2-introduces-grouped-query-attention")
        self.assertEqual(out["rel"], "INTRODUCES")
        self.assertEqual(out["component_uid"], "grouped-query-attention")
        self.assertEqual(out["arxiv_id"], "2307.09288")

    def test_verified_at_is_today(self):
        out = review.claim_to_seed_form("M", _claim(), arxiv_id="2307.09288", taken_uids=set())
        self.assertEqual(out["verified_at"], dt.date.today().isoformat())

    def test_verified_by_uses_claim_value_when_allowed(self):
        c = _claim(verified_by="official HuggingFace model card")
        out = review.claim_to_seed_form("M", c, arxiv_id="2307.09288", taken_uids=set())
        self.assertEqual(out["verified_by"], "official HuggingFace model card")

    def test_verified_by_defaults_to_ar5iv_when_missing(self):
        c = _claim()  # no verified_by
        out = review.claim_to_seed_form("M", c, arxiv_id="2307.09288", taken_uids=set())
        self.assertEqual(out["verified_by"], "ar5iv HTML")

    def test_verified_by_falls_back_when_disallowed(self):
        c = _claim(verified_by="some random blog post")
        out = review.claim_to_seed_form("M", c, arxiv_id="2307.09288", taken_uids=set())
        self.assertEqual(out["verified_by"], "ar5iv HTML")

    def test_quote_and_section_preserved(self):
        c = _claim(quote="The exact verbatim quote.", section="Section 3.1")
        out = review.claim_to_seed_form("M", c, arxiv_id="2307.09288", taken_uids=set())
        self.assertEqual(out["quote"], "The exact verbatim quote.")
        self.assertEqual(out["section"], "Section 3.1")


# ----------------------------------------------------- existing_claim_uids

class ExistingClaimUidsTests(unittest.TestCase):
    def test_returns_set(self):
        model = {"claims": [{"uid": "a"}, {"uid": "b"}]}
        out = review.existing_claim_uids(model)
        self.assertIsInstance(out, set)
        self.assertEqual(out, {"a", "b"})

    def test_empty_when_no_claims(self):
        self.assertEqual(review.existing_claim_uids({}), set())
        self.assertEqual(review.existing_claim_uids({"claims": []}), set())


# ----------------------------------------------------------- apply_to_seed

class ApplyToSeedTests(unittest.TestCase):
    def test_merges_accepted_claims_only(self):
        seed = _seed_with_model("TestModel-7B", "2307.09288")
        packet = {
            "model": "TestModel-7B",
            "arxiv_id": "2307.09288",
            "candidates": {
                "claims": [
                    _claim(component_uid="rope", decision="accept"),
                    _claim(component_uid="rms-norm",
                           quote="RMSNorm pre-normalization",
                           decision="accept"),
                    _claim(component_uid="swiglu-ffn",
                           quote="SwiGLU activation",
                           decision="reject"),
                ],
                "benchmark_rows": [],
            },
        }
        seed_copy = copy.deepcopy(seed)
        added, warnings = review.apply_to_seed(packet, seed_copy)
        self.assertEqual(added, 2)
        m = seed_copy["models"][0]
        self.assertEqual(len(m["claims"]), 2)
        components_added = {c["component_uid"] for c in m["claims"]}
        self.assertEqual(components_added, {"rope", "rms-norm"})
        # Source seed must NOT be mutated (we deepcopied)
        self.assertEqual(seed["models"][0]["claims"], [])

    def test_unknown_model_creates_new_entry(self):
        seed = _seed_with_model("KnownModel", "2307.09288")
        packet = {
            "model": "MissingModel",
            "arxiv_id": "2307.09288",
            "candidates": {"claims": [_claim()], "benchmark_rows": []},
        }
        added, warnings = review.apply_to_seed(packet, seed)
        # New behavior: review.apply_to_seed creates the model rather than warning.
        self.assertEqual(added, 1)
        self.assertTrue(any("created new model entry 'MissingModel'" in w for w in warnings))
        self.assertTrue(any(m["name"] == "MissingModel" for m in seed["models"]))

    def test_failed_validation_claims_skipped_with_warning(self):
        seed = _seed_with_model("TestModel-7B", "2307.09288")
        packet = {
            "model": "TestModel-7B",
            "arxiv_id": "2307.09288",
            "candidates": {
                "claims": [
                    _claim(decision="accept", passed=False),
                ],
                "benchmark_rows": [],
            },
        }
        added, warnings = review.apply_to_seed(packet, seed)
        self.assertEqual(added, 0)
        self.assertTrue(any("failed-validation" in w for w in warnings))

    def test_training_data_filled_when_model_field_empty(self):
        seed = _seed_with_model("TestModel-7B", "2307.09288")
        packet = {
            "model": "TestModel-7B",
            "arxiv_id": "2307.09288",
            "candidates": {
                "claims": [],
                "benchmark_rows": [],
                "training_data": {"tokens_B": 2000, "rlhf": True, "sources": ["public"]},
            },
        }
        added, warnings = review.apply_to_seed(packet, seed)
        td = seed["models"][0]["training_data"]
        self.assertEqual(td["tokens_B"], 2000)
        self.assertTrue(td["rlhf"])

    def test_uid_collision_within_batch_disambiguates(self):
        seed = _seed_with_model("TestModel-7B", "2307.09288")
        packet = {
            "model": "TestModel-7B",
            "arxiv_id": "2307.09288",
            "candidates": {
                "claims": [
                    _claim(component_uid="rope", quote="rope quote one",
                           section="S1", decision="accept"),
                    _claim(component_uid="rope", quote="rope quote two",
                           section="S2", decision="accept"),
                ],
                "benchmark_rows": [],
            },
        }
        added, _ = review.apply_to_seed(packet, seed)
        self.assertEqual(added, 2)
        uids = [c["uid"] for c in seed["models"][0]["claims"]]
        self.assertEqual(len(set(uids)), 2)  # no duplicates


if __name__ == "__main__":
    unittest.main()
