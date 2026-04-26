import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import duckdb
from jsonschema import Draft202012Validator

from scripts import atlas, graph, query, tavily_research, validate, validate_packets

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "seed" / "seed.json").read_text())
ATLAS_REPORT_SCHEMA = json.loads((ROOT / "schema" / "atlas_report.schema.json").read_text())


class RealDataRegressionTests(unittest.TestCase):
    def test_dataset_counts_and_provenance(self):
        self.assertEqual(len(SEED["models"]), 106)
        self.assertEqual(len(SEED["components"]), 39)
        self.assertEqual(len(SEED["papers"]), 90)

        allowed = {
            "ar5iv HTML",
            "PDF direct download verified",
            "Meta blog — arxiv paper withdrawn",
            "arxiv abstract — paper withdrawn",
            "huggingface.co/tiiuae/falcon-180B model card",
            "huggingface.co/mistralai/Mixtral-8x22B model card",
            "databricks.com blog post verified",
            "official HuggingFace model card",
            "official HuggingFace config",
            "official GitHub repository",
            "official lab blog post",
        }
        provenance = {c["verified_by"] for m in SEED["models"] for c in m.get("claims", [])}
        self.assertTrue(provenance.issubset(allowed))

    def test_benchmark_provenance_confidence_is_labeled(self):
        high_tokens = ("table", "fig", "figure", "section", "§", "appendix")
        seen = 0
        for model in SEED["models"]:
            for bp in model.get("benchmark_protocols", []):
                seen += 1
                self.assertIn("provenance_confidence", bp)
                self.assertIn("provenance_note", bp)
                self.assertIn(bp["provenance_confidence"], {"low", "medium", "high"})
                source = bp.get("source", "").lower()
                if bp["provenance_confidence"] == "high":
                    self.assertTrue(any(tok in source for tok in high_tokens))
                if bp["provenance_confidence"] == "low":
                    self.assertFalse(any(tok in source for tok in high_tokens))
        self.assertGreater(seen, 0)

    def test_phase6_strict_provenance_audit_flags(self):
        audited_models = {
            "DeepSeek-Coder-V2-236B",
            "Qwen2.5-Coder-32B",
            "CodeQwen1.5-7B",
            "Mathstral-7B",
            "BioMistral-7B",
            "FinGPT-13B",
            "LegalLlama-13B",
            "Meditron-70B",
            "KoLlama-13B",
            "HyperCLOVA-X-22B",
            "OpenCALM-7B",
            "Swallow-13B",
            "ruGPT-3.5-13B",
            "YaLM-100B",
            "GigaVerbo-7B",
            "Tucano-13B",
            "SeaLLM-7B",
            "Mistral-Saba-24B",
            "LLaVA-1.5-7B",
            "LLaVA-1.5-13B",
            "LLaVA-NeXT-34B",
            "Qwen-VL-Chat",
            "InstructBLIP-13B",
            "Kosmos-2",
            "RT-1",
            "RT-2",
        }
        source_tokens = ("table", "fig", "figure", "section", "§")

        found = 0
        for model in SEED["models"]:
            if model["name"] not in audited_models:
                continue
            found += 1
            for bp in model.get("benchmark_protocols", []):
                self.assertIn("provenance_confidence", bp)
                self.assertIn("provenance_note", bp)
                self.assertIn(bp["provenance_confidence"], {"low", "medium", "high"})

                src = bp.get("source", "").lower()
                has_explicit_citation = any(tok in src for tok in source_tokens)
                if not has_explicit_citation:
                    self.assertEqual(bp["provenance_confidence"], "low")
        self.assertEqual(found, len(audited_models))

    def test_validator_accepts_real_seed(self):
        validate.validate()

    def test_packet_validator_accepts_research_packets(self):
        validate_packets.validate()

    def test_lineage_justifications_are_explicit(self):
        by_uid = {
            c["uid"]: c
            for m in SEED["models"]
            for c in m.get("claims", [])
        }
        expected = {
            "falcon-introduces-gelu",
            "mistral-introduces-gqa",
            "mistral-prefill-chunking",
            "ds67b-introduces-gqa",
            "qwen25-vocab-151k",
            "dsv3-introduces-aux-free-lb",
        }
        for uid in expected:
            self.assertIn(uid, by_uid)
            self.assertTrue(by_uid[uid].get("lineage_justification"))

    def test_query_results_from_real_data(self):
        diff_text = query.run_query(
            "diff",
            Namespace(
                model="LLaMA-3",
                component="rope",
                benchmark="MMLU",
                include_unverified=False,
                include_low_confidence=False,
                relaxed_benchmark_protocol=False,
            ),
        )
        self.assertIn("tiktoken BPE tokenizer", diff_text)
        self.assertIn("SentencePiece BPE tokenizer", diff_text)

        verified_text = query.run_query(
            "verified_claims",
            Namespace(
                model="Mistral-7B",
                component="rope",
                benchmark="MMLU",
                include_unverified=False,
                include_low_confidence=False,
                relaxed_benchmark_protocol=False,
            ),
        )
        self.assertIn("Mistral-7B", verified_text)
        self.assertEqual(len(verified_text.splitlines()) - 1, 8)

        untouched_text = query.run_query(
            "untouched_core",
            Namespace(
                model="Mistral-7B",
                component="rope",
                benchmark="MMLU",
                include_unverified=False,
                include_low_confidence=False,
                relaxed_benchmark_protocol=False,
            ),
        )
        self.assertEqual(len(untouched_text.splitlines()) - 1, 20)
        self.assertIn("GPT-2", untouched_text)
        self.assertIn("DeepSeek-V3", untouched_text)

        branch_text = query.run_query(
            "branch_profile",
            Namespace(
                model="LLaMA-3",
                component="rope",
                benchmark="MMLU",
                include_unverified=False,
                include_low_confidence=False,
                relaxed_benchmark_protocol=False,
            ),
        )
        self.assertIn("attention", branch_text)
        self.assertIn("tokenizer", branch_text)
        self.assertIn("modifies", branch_text)
        self.assertEqual(len(branch_text.splitlines()) - 1, 6)

    def test_graph_results_from_real_data(self):
        g, _, _ = graph.build_graph(SEED)
        path_text = graph.shortest_path(g, "Transformer", "DeepSeek-V3")
        self.assertIn("Transformer (2017)", path_text)
        self.assertIn("DeepSeek-V3", path_text)
        self.assertIn("Hops:", path_text)

        descendants_text = graph.descendants(g, "Transformer")
        self.assertIn("GPT-2", descendants_text)
        self.assertIn("DeepSeek-V3", descendants_text)

        branches_text = graph.branches(SEED)
        self.assertIn("Meta", branches_text)
        self.assertIn("LLaMA-3", branches_text)

        release_diff_text = graph.release_diff(SEED, "LLaMA-3")
        self.assertIn("Release diff: LLaMA-3", release_diff_text)
        self.assertIn("INTRODUCES", release_diff_text)

        shared_core_text = graph.shared_core(SEED, min_orgs=8)
        self.assertIn("RoPE", shared_core_text)
        self.assertIn("RMSNorm", shared_core_text)

        release_summary_text = graph.release_summary(SEED, "DeepSeek-V3")
        self.assertIn("DeepSeek-V3", release_summary_text)
        self.assertIn("Benchmarks", release_summary_text)

    def test_atlas_reports_from_real_data(self):
        core = atlas.answer("what is the convergent core?", data=SEED)
        self.assertEqual(core["report_id"], "convergent-core")
        self.assertIn("RoPE", json.dumps(core))
        self.assertIn("RMSNorm", json.dumps(core))
        self.assertTrue(core["evidence"])

        novelty = atlas.answer("is DeepSeek-V3 architecturally novel?", data=SEED)
        self.assertEqual(novelty["report_id"], "novelty-score")
        self.assertIn("DeepSeek-V3", novelty["title"])
        self.assertGreaterEqual(novelty["evidence"][0]["score"], 0)

        benchmark_risk = atlas.answer("which benchmark protocols are risky?", data=SEED)
        self.assertEqual(benchmark_risk["report_id"], "benchmark-risk")
        self.assertIn("Supporting Queries", atlas.report_to_markdown(benchmark_risk))

        timeline = atlas.answer("show component timeline", component="rope", data=SEED)
        self.assertEqual(timeline["report_id"], "component-timeline")
        self.assertIn("RoPE", timeline["title"])
        self.assertTrue(timeline["evidence"][0]["timeline"])

        pairwise = atlas.pairwise_diff_report(SEED, base_model="LLaMA-2", target_model="LLaMA-3")
        self.assertEqual(pairwise["report_id"], "pairwise-diff")
        self.assertIn("LLaMA-2", pairwise["title"])
        self.assertIn("LLaMA-3", pairwise["title"])

        sources = atlas.source_discovery_report()
        self.assertEqual(sources["report_id"], "source-discovery")
        self.assertGreaterEqual(len(sources["evidence"]), 1)
        self.assertIn("Tavily packets are discovery leads only", sources["caveats"][0])
        self.assertIn("curation_readiness", sources["evidence"][0])

        curation_prompt = atlas.curation_prompt_report(packet_name="deepseek-coder-v2")
        self.assertEqual(curation_prompt["report_id"], "curation-prompt")
        self.assertIn("Do not treat Tavily snippets as evidence", json.dumps(curation_prompt))

        models = atlas.model_catalog_report(SEED, claimed_only=True, limit=5)
        self.assertEqual(models["report_id"], "model-catalog")
        self.assertLessEqual(len(models["evidence"]), 5)
        self.assertTrue(all(row["has_claims"] for row in models["evidence"]))

        components = atlas.component_catalog_report(SEED, component_type="attention", limit=5)
        self.assertEqual(components["report_id"], "component-catalog")
        self.assertLessEqual(len(components["evidence"]), 5)
        self.assertTrue(all(row["type"] == "attention" for row in components["evidence"]))

        evidence = atlas.evidence_report(SEED, model_name="LLaMA-3", component_uid="rope")
        self.assertEqual(evidence["report_id"], "evidence")
        self.assertIn("quote-backed", evidence["answer"])
        self.assertTrue(evidence["evidence"])

        demo = atlas.demo_bundle(SEED)
        self.assertEqual(demo["bundle_id"], "hacknation-demo")
        self.assertIn("convergent-core", demo["demo_order"])
        self.assertGreaterEqual(len(demo["reports"]), 5)

        schema = atlas.openapi_schema()
        self.assertIn("/demo", schema["paths"])
        self.assertIn("/models", schema["paths"])
        self.assertIn("/components", schema["paths"])
        self.assertIn("/evidence", schema["paths"])
        self.assertIn("/curation-prompt", schema["paths"])
        self.assertIn("/taxonomy", schema["paths"])
        self.assertIn("/claims/queue", schema["paths"])
        self.assertIn("/claim/preview", schema["paths"])

    def test_atlas_reports_match_schema(self):
        validator = Draft202012Validator(ATLAS_REPORT_SCHEMA)
        reports = [
            atlas.convergent_core_report(SEED),
            atlas.component_timeline_report(SEED, component_uid="rope"),
            atlas.evidence_report(SEED, model_name="LLaMA-3", component_uid="rope"),
            atlas.source_discovery_report(packet_name="deepseek-coder-v2"),
        ]
        for report in reports:
            validator.validate(report)

    def test_claim_pr_preview_and_queue(self):
        taxonomy = atlas.taxonomy_report()
        self.assertEqual(taxonomy["report_id"], "taxonomy")
        self.assertIn("MODIFIES", taxonomy["evidence"][0]["rel"])
        self.assertIn("ar5iv HTML", taxonomy["evidence"][0]["verified_by"])

        preview = atlas.claim_preview_report(
            SEED,
            {
                "model": "LLaMA-3",
                "component_uid": "rope",
                "rel": "MODIFIES",
                "arxiv_id": "2407.21783",
                "section": "§3.1",
                "quote": "We increase the RoPE base frequency hyperparameter to 500,000.",
                "verified_by": "ar5iv HTML",
            },
        )
        self.assertEqual(preview["report_id"], "claim-preview")
        root = preview["evidence"][0]
        self.assertEqual(root["errors"], [])
        self.assertIn("contrib/claims/", root["suggested_path"])
        self.assertIn('"model": "LLaMA-3"', root["file_content"])

        invalid = atlas.claim_preview_report(
            SEED,
            {
                "model": "Not-A-Model",
                "component_uid": "not-a-component",
                "rel": "INVALID",
                "arxiv_id": "0000.00000",
                "section": "",
                "quote": "",
                "verified_by": "random blog",
            },
        )
        self.assertGreaterEqual(len(invalid["evidence"][0]["errors"]), 5)

        with tempfile.TemporaryDirectory() as tmpdir:
            old_claims_dir = atlas.CLAIMS_DIR
            atlas.CLAIMS_DIR = Path(tmpdir)
            try:
                payload = json.loads(root["file_content"])
                (atlas.CLAIMS_DIR / "valid-claim.json").write_text(json.dumps(payload))
                queue = atlas.claim_queue_report(SEED)
                self.assertEqual(queue["report_id"], "claim-queue")
                self.assertEqual(queue["evidence"][0]["items"][0]["ok"], True)
            finally:
                atlas.CLAIMS_DIR = old_claims_dir

    def test_tavily_source_classification_requires_official_owner(self):
        official = tavily_research.classify_source(
            "https://huggingface.co/microsoft/phi-2",
            model="Phi-2",
            org="Microsoft",
            title="microsoft/phi-2",
        )
        self.assertEqual(official["source_class"], "official_huggingface_model_card")

        community = tavily_research.classify_source(
            "https://huggingface.co/TheBloke/phi-2-GPTQ",
            model="Phi-2",
            org="Microsoft",
            title="TheBloke/phi-2-GPTQ",
        )
        self.assertEqual(community["source_class"], "discovery_only")

        github = tavily_research.classify_source(
            "https://github.com/random-user/phi-2-wrapper",
            model="Phi-2",
            org="Microsoft",
            title="random-user/phi-2-wrapper",
        )
        self.assertEqual(github["source_class"], "discovery_only")

    def test_benchmark_protocol_invariants(self):
        for model in SEED["models"]:
            seen_rows = set()
            phases_by_metric = {}

            for bp in model.get("benchmark_protocols", []):
                key = (bp["benchmark"], bp["shots"], bp["harness"], bp["source"])
                self.assertNotIn(key, seen_rows, msg=f"Duplicate benchmark row in {model['name']}: {key}")
                seen_rows.add(key)

                metric_key = (bp["benchmark"], bp["shots"], bp["harness"])
                phase = None
                source = bp["source"].lower()
                if "(base model)" in source:
                    phase = "base"
                elif "(it model)" in source:
                    phase = "it"

                if phase:
                    phases_by_metric.setdefault(metric_key, set()).add(phase)

            for metric_key, phases in phases_by_metric.items():
                self.assertFalse(
                    "base" in phases and "it" in phases,
                    msg=f"Mixed Base/IT entries in {model['name']} for {metric_key}",
                )

    def test_vlm_and_robotics_protocol_invariants(self):
        vlm_metrics = {"MMMU", "ScienceQA", "TextVQA"}
        robotics_prefix = "Robot"

        vlm_rows = 0
        robotics_rows = 0
        for model in SEED["models"]:
            for bp in model.get("benchmark_protocols", []):
                benchmark = bp["benchmark"]
                if benchmark in vlm_metrics:
                    vlm_rows += 1
                    self.assertEqual(
                        bp["shots"],
                        0,
                        msg=f"VLM benchmark must be 0-shot in {model['name']}: {benchmark}",
                    )
                    self.assertEqual(
                        bp["harness"],
                        "reported",
                        msg=f"VLM benchmark must use reported harness in {model['name']}: {benchmark}",
                    )

                if benchmark.startswith(robotics_prefix):
                    robotics_rows += 1
                    self.assertEqual(
                        bp["shots"],
                        0,
                        msg=f"Robotics benchmark must be 0-shot in {model['name']}: {benchmark}",
                    )
                    self.assertEqual(
                        bp["harness"],
                        "reported",
                        msg=f"Robotics benchmark must use reported harness in {model['name']}: {benchmark}",
                    )
                    self.assertGreaterEqual(bp["score"], 0)
                    self.assertLessEqual(bp["score"], 100)

        # VLM and robotics stubs have no benchmark_protocols (stripped: non-citable sources).
        # The invariant checks above still run for any future entries added with real provenance.

    def test_low_confidence_provenance_filtered_by_default(self):
        strict_text = query.run_query(
            "verified_claims",
            Namespace(
                model="LLaMA-4",
                component="rope",
                benchmark="MMLU",
                include_unverified=False,
                include_low_confidence=False,
                relaxed_benchmark_protocol=False,
            ),
        )
        self.assertNotIn("LLaMA-4", strict_text)

        relaxed_text = query.run_query(
            "verified_claims",
            Namespace(
                model="LLaMA-4",
                component="rope",
                benchmark="MMLU",
                include_unverified=False,
                include_low_confidence=True,
                relaxed_benchmark_protocol=False,
            ),
        )
        self.assertIn("LLaMA-4", relaxed_text)

    def test_protocol_safe_mmlu_default_is_stricter(self):
        con = duckdb.connect()
        query.load(con)
        strict_count = con.execute(
            """
            SELECT count(*)
            FROM benchmarks b
            WHERE b.benchmark = 'MMLU'
              AND b.shots = 5
              AND b.harness = 'reported'
              AND lower(b.source) NOT LIKE '%(it model)%'
            """
        ).fetchone()[0]
        relaxed_count = con.execute(
            """
            SELECT count(*)
            FROM benchmarks b
            WHERE b.benchmark = 'MMLU'
            """
        ).fetchone()[0]
        self.assertLessEqual(strict_count, relaxed_count)


if __name__ == "__main__":
    unittest.main()
