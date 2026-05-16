"""Tests for the alias_of model schema feature.

alias_of marks a model as a non-architectural release of a base model.
Validator must enforce:
- Target model must exist in the seed.
- Aliases cannot carry their own claims.
- Aliases cannot carry derives_from edges.
- Aliases cannot point at other aliases.
- Aliases cannot form cycles.

Fixtures are written to a temp file and validate.SEED_PATH is monkey-patched
so tests stay hermetic from the production seed.
"""

import copy
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import validate


def _base_seed():
    """Minimal valid seed with one fully-specified base model."""
    return {
        "papers": [
            {
                "arxiv_id": "2307.09288",
                "title": "LLaMA 2: Open Foundation and Fine-Tuned Chat Models",
                "year": 2023,
                "authors": ["Touvron et al."],
                "url": "https://arxiv.org/abs/2307.09288",
            },
            {
                "arxiv_id": "1706.03762",
                "title": "Attention Is All You Need",
                "year": 2017,
                "authors": ["Vaswani et al."],
                "url": "https://arxiv.org/abs/1706.03762",
            },
        ],
        "components": [
            {
                "uid": "rope",
                "name": "Rotary Position Embedding",
                "type": "pe",
                "description": "Rotary positional embedding.",
                "introduced_in": "1706.03762",
                "params": {},
            }
        ],
        "models": [
            {
                "name": "LLaMA-2",
                "year": 2023,
                "org": "Meta",
                "params_total_B": 70.0,
                "params_active_B": 70.0,
                "context_length": 4096,
                "arxiv_id": "2307.09288",
                "architecture": "dense",
                "license": "Llama-2",
                "training_data": {"tokens_B": 2000, "sources": ["web"], "rlhf": False},
                "derives_from": [],
                "benchmark_protocols": [],
                "claims": [
                    {
                        "uid": "llama2-introduces-rope",
                        "rel": "INTRODUCES",
                        "component_uid": "rope",
                        "arxiv_id": "2307.09288",
                        "section": "Section 2",
                        "quote": "We use RoPE positional embeddings.",
                        "verified_at": "2024-01-01",
                        "verified_by": "ar5iv HTML",
                    }
                ],
            }
        ],
    }


class AliasOfValidationTests(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._orig_seed_path = validate.SEED_PATH

    def tearDown(self):
        validate.SEED_PATH = self._orig_seed_path

    def _run(self, seed):
        seed_path = Path(self._tmp.name) / "seed.json"
        seed_path.write_text(json.dumps(seed))
        validate.SEED_PATH = seed_path

        buf = io.StringIO()
        exit_code = 0
        try:
            with redirect_stdout(buf):
                validate.validate()
        except SystemExit as exc:
            exit_code = exc.code or 0
        return exit_code, buf.getvalue()

    # --- positive case ---

    def test_valid_alias_of_accepted(self):
        seed = _base_seed()
        seed["models"].append(
            {
                "name": "Llama-2-Hypothetical",
                "year": 2023,
                "org": "Meta",
                "params_total_B": 70.0,
                "params_active_B": 70.0,
                "context_length": 4096,
                "arxiv_id": "2307.09288",
                "architecture": "dense",
                "license": "Llama-2",
                "training_data": {"tokens_B": 2000, "sources": ["web"], "rlhf": False},
                "derives_from": [],
                "benchmark_protocols": [],
                "claims": [],
                "alias_of": "LLaMA-2",
            }
        )
        code, out = self._run(seed)
        self.assertEqual(code, 0, msg=out)
        self.assertIn("OK", out)

    # --- negative cases ---

    def test_alias_of_unknown_target_rejected(self):
        seed = _base_seed()
        seed["models"].append(
            {
                "name": "Llama-2-Hypothetical",
                "year": 2023,
                "org": "Meta",
                "params_total_B": 70.0,
                "params_active_B": 70.0,
                "context_length": 4096,
                "arxiv_id": "2307.09288",
                "architecture": "dense",
                "license": "Llama-2",
                "training_data": {"tokens_B": 2000, "sources": ["web"], "rlhf": False},
                "derives_from": [],
                "benchmark_protocols": [],
                "claims": [],
                "alias_of": "NotARealModel",
            }
        )
        code, out = self._run(seed)
        self.assertNotEqual(code, 0)
        self.assertIn("alias_of 'NotARealModel' not found in seed", out)

    def test_alias_with_claims_rejected(self):
        seed = _base_seed()
        seed["models"].append(
            {
                "name": "Llama-2-Hypothetical",
                "year": 2023,
                "org": "Meta",
                "params_total_B": 70.0,
                "params_active_B": 70.0,
                "context_length": 4096,
                "arxiv_id": "2307.09288",
                "architecture": "dense",
                "license": "Llama-2",
                "training_data": {"tokens_B": 2000, "sources": ["web"], "rlhf": False},
                "derives_from": [],
                "benchmark_protocols": [],
                "claims": [
                    {
                        "uid": "hypo-reuses-rope",
                        "rel": "REUSES",
                        "component_uid": "rope",
                        "arxiv_id": "2307.09288",
                        "section": "Section 2",
                        "quote": "We reuse RoPE.",
                        "verified_at": "2024-01-01",
                        "verified_by": "ar5iv HTML",
                    }
                ],
                "alias_of": "LLaMA-2",
            }
        )
        code, out = self._run(seed)
        self.assertNotEqual(code, 0)
        self.assertIn("alias_of set but claims is non-empty", out)

    def test_alias_with_derives_from_rejected(self):
        seed = _base_seed()
        seed["models"].append(
            {
                "name": "Llama-2-Hypothetical",
                "year": 2023,
                "org": "Meta",
                "params_total_B": 70.0,
                "params_active_B": 70.0,
                "context_length": 4096,
                "arxiv_id": "2307.09288",
                "architecture": "dense",
                "license": "Llama-2",
                "training_data": {"tokens_B": 2000, "sources": ["web"], "rlhf": False},
                "derives_from": [
                    {"parent": "LLaMA-2", "reason": "fine-tune of base"}
                ],
                "benchmark_protocols": [],
                "claims": [],
                "alias_of": "LLaMA-2",
            }
        )
        code, out = self._run(seed)
        self.assertNotEqual(code, 0)
        self.assertIn("alias_of set but derives_from is non-empty", out)

    def test_alias_cycle_rejected(self):
        seed = _base_seed()
        # Strip claims off LLaMA-2 so it can be marked as alias (we want a cycle
        # A <-> B; both must satisfy the no-claims rule first or other errors mask).
        seed["models"][0]["claims"] = []
        seed["models"][0]["alias_of"] = "Llama-2-Hypothetical"
        seed["models"].append(
            {
                "name": "Llama-2-Hypothetical",
                "year": 2023,
                "org": "Meta",
                "params_total_B": 70.0,
                "params_active_B": 70.0,
                "context_length": 4096,
                "arxiv_id": "2307.09288",
                "architecture": "dense",
                "license": "Llama-2",
                "training_data": {"tokens_B": 2000, "sources": ["web"], "rlhf": False},
                "derives_from": [],
                "benchmark_protocols": [],
                "claims": [],
                "alias_of": "LLaMA-2",
            }
        )
        code, out = self._run(seed)
        self.assertNotEqual(code, 0)
        self.assertIn("cycle detected", out)

    def test_alias_chain_rejected(self):
        seed = _base_seed()
        # First alias of LLaMA-2 (valid in isolation).
        seed["models"].append(
            {
                "name": "Llama-2-Chat",
                "year": 2023,
                "org": "Meta",
                "params_total_B": 70.0,
                "params_active_B": 70.0,
                "context_length": 4096,
                "arxiv_id": "2307.09288",
                "architecture": "dense",
                "license": "Llama-2",
                "training_data": {"tokens_B": 2000, "sources": ["web"], "rlhf": False},
                "derives_from": [],
                "benchmark_protocols": [],
                "claims": [],
                "alias_of": "LLaMA-2",
            }
        )
        # Second alias points at the alias rather than the real model -> reject.
        seed["models"].append(
            {
                "name": "Llama-2-Chat-Mirror",
                "year": 2023,
                "org": "Meta",
                "params_total_B": 70.0,
                "params_active_B": 70.0,
                "context_length": 4096,
                "arxiv_id": "2307.09288",
                "architecture": "dense",
                "license": "Llama-2",
                "training_data": {"tokens_B": 2000, "sources": ["web"], "rlhf": False},
                "derives_from": [],
                "benchmark_protocols": [],
                "claims": [],
                "alias_of": "Llama-2-Chat",
            }
        )
        code, out = self._run(seed)
        self.assertNotEqual(code, 0)
        self.assertIn(
            "points at another alias",
            out,
        )


if __name__ == "__main__":
    unittest.main()
