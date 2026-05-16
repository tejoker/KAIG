"""Tests for scripts/novelty.py."""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "seed" / "seed.json").read_text())

# Importable form for direct unit tests.
sys.path.insert(0, str(ROOT))
from scripts import novelty  # noqa: E402


def _run_cli(*args: str, seed: Path | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(ROOT / "scripts" / "novelty.py")]
    cmd.extend(args)
    if seed is not None:
        cmd.extend(["--seed", str(seed)])
    return subprocess.run(
        cmd,
        cwd=str(ROOT),
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


class NoveltyScriptTests(unittest.TestCase):
    def test_script_runs_without_error(self) -> None:
        result = _run_cli()
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stderr: {result.stderr}",
        )
        self.assertTrue(result.stdout.strip(), "stdout was empty")

    def test_every_model_appears_in_text_output(self) -> None:
        result = _run_cli()
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        stdout = result.stdout
        missing: list[str] = []
        for model in SEED["models"]:
            # Models render as "Name (YEAR) -- org" headers.
            header = f"{model['name']} ({model['year']})"
            if header not in stdout:
                missing.append(header)
        self.assertEqual(missing, [], f"missing from stdout: {missing[:5]}")

    def test_markdown_output_is_well_formed(self) -> None:
        result = _run_cli("--format", "markdown")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        md = result.stdout

        self.assertTrue(md.startswith("# KAIG Novelty Report"))
        self.assertIn("## Architecturally novel models", md)
        self.assertIn("## Reuse-only models", md)

        # Every section header should be on its own line and non-empty.
        for line in md.splitlines():
            if line.startswith("#"):
                self.assertRegex(line, r"^#{1,3} \S")

        # No stray placeholder tokens, no emojis from accidental copy/paste.
        self.assertNotIn("TODO", md)
        self.assertNotIn("FIXME", md)

        # Sanity: more than 100, fewer than 2000 lines.
        n = len(md.splitlines())
        self.assertGreater(n, 100)
        self.assertLess(n, 2000)

        # H3 section count equals novel-model count reported in summary line.
        summary = re.search(
            r"Architecturally novel models: \*\*(\d+)\*\*\. "
            r"Reuse-only \(alias candidates\): \*\*(\d+)\*\*\. "
            r"Already aliased: \*\*(\d+)\*\*",
            md,
        )
        self.assertIsNotNone(summary, "summary counts line missing")
        novel_n = int(summary.group(1))
        reuse_n = int(summary.group(2))
        aliased_n = int(summary.group(3))
        self.assertEqual(novel_n + reuse_n + aliased_n, len(SEED["models"]))

        h3 = re.findall(r"^### .+", md, flags=re.MULTILINE)
        self.assertEqual(len(h3), novel_n)

    def test_novel_only_filters(self) -> None:
        result = _run_cli("--novel-only")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        # Every block in novel-only output must contain at least one
        # INTRODUCES/MODIFIES/REMOVES line with a nonzero count.
        blocks = [b for b in result.stdout.split("\n\n") if b.strip()]
        for block in blocks:
            has_delta = any(
                re.search(rf"{rel}\s*\(\d+\):", block) and not re.search(rf"{rel}\s*\(0\):", block)
                for rel in ("INTRODUCES", "MODIFIES", "REMOVES")
            )
            # Each block is one model. Confirm at least one nonzero delta.
            self.assertTrue(
                has_delta,
                msg=f"non-novel block leaked into --novel-only output:\n{block}",
            )

    def test_single_model_view(self) -> None:
        result = _run_cli("--model", "LLaMA-3")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("LLaMA-3", result.stdout)
        self.assertIn("INTRODUCES", result.stdout)
        self.assertIn("ancestor chain", result.stdout)

    def test_unknown_model_returns_error(self) -> None:
        result = _run_cli("--model", "Nonexistent-9999")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not found", result.stderr.lower())

    def test_deterministic_output(self) -> None:
        a = _run_cli("--format", "markdown")
        b = _run_cli("--format", "markdown")
        self.assertEqual(a.returncode, 0)
        self.assertEqual(b.returncode, 0)
        self.assertEqual(a.stdout, b.stdout)


class NoveltyUnitTests(unittest.TestCase):
    def test_ancestors_basic_chain(self) -> None:
        models_by_name = {m["name"]: m for m in SEED["models"]}
        chain = novelty.ancestors("LLaMA-3", models_by_name)
        # LLaMA-3 -> LLaMA-2 -> LLaMA-1 -> GPT-3 -> GPT-2 -> Transformer.
        self.assertIn("Transformer", chain)
        self.assertIn("GPT-2", chain)
        self.assertIn("LLaMA-2", chain)

    def test_handles_missing_optional_fields(self) -> None:
        model = {
            "name": "ZeroClaims",
            "year": 2030,
            "org": "Lab",
            # no claims, no derives_from
        }
        nov = novelty.compute_novelty(model, {"ZeroClaims": model})
        self.assertEqual(nov.total_claims, 0)
        self.assertEqual(nov.introduces, [])
        self.assertEqual(nov.modifies, [])
        self.assertEqual(nov.removes, [])
        self.assertEqual(nov.reuses_new, [])
        self.assertEqual(nov.carried, [])
        self.assertFalse(nov.is_novel)

    def test_cycle_detection_via_compute_all(self) -> None:
        cyclic = {
            "papers": [],
            "components": [{"uid": "x"}],
            "models": [
                {
                    "name": "A",
                    "year": 2020,
                    "org": "L",
                    "derives_from": [{"parent": "B"}],
                    "claims": [],
                },
                {
                    "name": "B",
                    "year": 2021,
                    "org": "L",
                    "derives_from": [{"parent": "A"}],
                    "claims": [],
                },
            ],
        }

        models_by_name = {m["name"]: m for m in cyclic["models"]}
        with self.assertRaises(novelty.CycleError):
            novelty.ancestors("A", models_by_name)
        with self.assertRaises(novelty.CycleError):
            novelty.ancestors("B", models_by_name)

    def test_cycle_detection_cli_errors_cleanly(self) -> None:
        cyclic = {
            "papers": [],
            "components": [],
            "models": [
                {
                    "name": "A",
                    "year": 2020,
                    "org": "L",
                    "derives_from": [{"parent": "B"}],
                    "claims": [],
                },
                {
                    "name": "B",
                    "year": 2021,
                    "org": "L",
                    "derives_from": [{"parent": "A"}],
                    "claims": [],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            seed_path = Path(tmp) / "seed.json"
            seed_path.write_text(json.dumps(cyclic))
            result = _run_cli(seed=seed_path)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("cycle", result.stderr.lower())

    def test_unknown_parent_does_not_crash(self) -> None:
        seed = {
            "papers": [],
            "components": [],
            "models": [
                {
                    "name": "Orphan",
                    "year": 2024,
                    "org": "L",
                    "derives_from": [{"parent": "DoesNotExist"}],
                    "claims": [
                        {
                            "rel": "INTRODUCES",
                            "component_uid": "thing",
                            "uid": "u1",
                        }
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            seed_path = Path(tmp) / "seed.json"
            seed_path.write_text(json.dumps(seed))
            result = _run_cli(seed=seed_path)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self.assertIn("Orphan", result.stdout)

    def test_carried_components_are_subset_of_ancestor_components(self) -> None:
        models_by_name = {m["name"]: m for m in SEED["models"]}
        for model in SEED["models"]:
            nov = novelty.compute_novelty(model, models_by_name)
            # carried set must come from ancestor reach
            inherited = novelty._inherited_components(
                nov.ancestor_chain, models_by_name
            )
            for comp in nov.carried:
                self.assertIn(
                    comp,
                    inherited,
                    msg=f"{model['name']}: carried comp {comp} not in ancestor reach",
                )
            for comp in nov.reuses_new:
                self.assertNotIn(
                    comp,
                    inherited,
                    msg=f"{model['name']}: reuses_new comp {comp} was inherited",
                )


if __name__ == "__main__":
    unittest.main()
