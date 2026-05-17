# KAIG — Knowledge Artifact Innovation Graph

KAIG is a component-level diff tracker for open-source LLM architectures. Every model release is a commit, every architectural change is a diff, and every claim links back to a paper section and verbatim quote. Current dataset: 116 models (93 claimed + 23 aliased), 435 claims, 67 components, 137 source papers, 80% benchmark coverage, all under strict provenance validators.

![KAIG Atlas demo (offline-snapshot mode)](frontend/docs/screenshot-home.png)

![KAIG 30-second one-pager (layout preview)](demo/preview.svg)

*Try it yourself:* `make demo`, or open [`demo/index.html`](demo/index.html). The one-pager is self-contained (vanilla HTML + a 60&nbsp;KB slice of `seed/seed.json`), and shows the LLaMA-2 &rarr; LLaMA-3 component diff, the convergent core across organizations, an end-to-end claim record, and the RoPE diffusion timeline. Regenerate the embedded slice with `make demo-data`.

Scope and release boundaries: [docs/SCOPE.md](docs/SCOPE.md). Git-like graph model: [docs/GIT_LIKE_GRAPH.md](docs/GIT_LIKE_GRAPH.md). Novelty diff per model: [NOVELTY.md](NOVELTY.md). Dataset evolution: [CHANGELOG.md](CHANGELOG.md).

## Why KAIG vs HuggingFace model cards or PapersWithCode

KAIG does not compete on coverage. PapersWithCode lists more models. HuggingFace `config.json` gives exact parameter counts. Neither enforces quote-anchored architectural provenance: every KAIG claim ships with `section`, verbatim `quote`, `verified_at`, and `verified_by`, validated by CI. That makes KAIG the right tool only when the question is "where exactly is the evidence" or "how did this design choice spread across labs".

| Need | Use | KAIG |
|---|---|---|
| Param count of model X | HuggingFace `config.json` | Use HF |
| List all models that use GQA | PapersWithCode / HF search | `query.py recurrence` (quote-backed) |
| Did LLaMA-3 introduce or reuse RoPE — show paper section and verbatim quote | KAIG | `query.py claim --model LLaMA-3` |
| How fast did SwiGLU spread across orgs after 2023 | KAIG | `query.py diffusion --component swiglu-ffn` |
| Which components correlate with high MMLU at a fixed size | KAIG | `query.py arch_vs_bench` |

## 60-second start

```bash
pip install -e ".[dev]"
.venv/bin/python scripts/validate.py
.venv/bin/python scripts/query.py claim --model LLaMA-3
.venv/bin/python scripts/atlas.py ask "what is the convergent core?"
```

Full query list: `python scripts/query.py --help`. Full Atlas CLI: `python scripts/atlas.py --help`. HTTP server: `python scripts/atlas.py serve` then `GET /openapi.json`.

## Data shape

`seed/seed.json` is the single source of truth.

```
{
  "papers": [{"arxiv_id", "title", "year", "authors", "url"}],
  "components": [{"uid", "name", "type", "description", "introduced_in", "params"}],
  "models": [{
    "name", "year", "org", "params_total_B", "params_active_B",
    "context_length", "arxiv_id", "architecture", "license",
    "training_data": {"tokens_B", "sources", "rlhf"},
    "derives_from": [{"parent", "reason"}],
    "benchmark_protocols": [{"benchmark", "shots", "harness", "source", "score"}],
    "claims": [{
      "uid", "rel", "component_uid", "arxiv_id",
      "section", "table", "quote",
      "verified_at", "verified_by"
    }]
  }]
}
```

`rel` values: `INTRODUCES` | `REUSES` | `MODIFIES` | `REMOVES`. `harness` values: `reported` | `lm-eval` | `internal`. Cross-harness MMLU comparisons are approximate — use `query.py harness_compare` to surface the split.

## Scope

86 claimed open-source models 2017–2025 across 34 organizations, 45 reusable components (attention, norm, pe, ffn, tokenizer, training_obj, optimizer, data, arch, ssm). Lineage edges only encode direct architectural inheritance, not technique adoption. Benchmark rows store protocol metadata (shots, harness, source) so `/benchmark-risk` can flag mixed-protocol comparisons.

Out of scope:

| Model family | Reason |
|---|---|
| GPT-4, GPT-4o, o1, o3 | No architecture paper; OpenAI has not published internals |
| Claude 1 / 2 / 3 / 3.5 / 4 | No architecture paper; Anthropic has not published internals |
| Gemini 1 / 1.5 / 2 | No architecture paper; Google DeepMind has not published internals |
| PaLM / PaLM-2 | Architecture partially described but not at component-claim granularity |
| Grok-1.5+ | No architecture paper |

Closed-model scores occasionally appear in benchmark rows to contextualize open-model performance. They never become nodes with claims — no traceable paper section to anchor.

## Pipeline

Paper to reviewed claim:

```bash
python scripts/extract.py --model LLaMA-3.1-8B
python scripts/review.py extraction_candidates/llama-3-1-8b.candidates.json --interactive --apply
```

Every proposed quote is re-validated as a verbatim substring of the fetched paper text before merge. Full reference: [docs/EXTRACTION_PIPELINE.md](docs/EXTRACTION_PIPELINE.md). Source discovery (Tavily): [docs/AUTONOMOUS_CURATION.md](docs/AUTONOMOUS_CURATION.md).

## Validators

```bash
python scripts/validate.py            # schema + ID uniqueness + section/quote present + cycle detection
python scripts/validate_arxiv.py      # arxiv ID format; --network to resolve each ID
python scripts/validate_packets.py    # Tavily packet structure
```

`validate.py` enforces strict `verified_by` taxonomy, benchmark schema quality, explicit `lineage_justification` on re-introduced `INTRODUCES` claims, and lineage acyclicity. CI runs all three plus regression tests on every push and PR via [.github/workflows/ci.yml](.github/workflows/ci.yml).

## Contributing

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md). One claim per PR is fine. Every claim requires `section` and verbatim `quote` from the paper. No section, not mergeable. Anonymous PRs accepted — reviewed on evidence quality, not authorship.

Cleanup history (how the seed reached zero stubs): [docs/STUB_RESOLUTION_LOG.md](docs/STUB_RESOLUTION_LOG.md).

## Cite

If you use KAIG data or methodology in your work, cite via the metadata in [CITATION.cff](CITATION.cff).

## Known limitations

### Models with no formal arxiv paper

| Model | Situation | Best available source |
|---|---|---|
| **LLaMA-4** | arxiv:2601.11659 was submitted and withdrawn the same day (Jan 15 2026) by arXiv administrators — unauthorized third-party submission with incorrect authorship, not from Meta. No replacement posted. | Official benchmark table at llama.com/models/llama-4 and HuggingFace model card for Llama-4-Scout-17B-16E. Claims sourced from the Meta AI blog (April 5 2025). `verified_by = "Meta blog — arxiv paper withdrawn"`. |
| **Mixtral-8x22B** | No arxiv paper exists. Released via blog post April 17 2024 (mistral.ai/news/mixtral-8x22b). The only Mixtral arxiv paper (2401.04088) covers 8x7B only. | HuggingFace model card plus Mistral blog. Architecture sourced from published model config. MMLU 77.3 is community-reported (no official numeric table). `verified_by = "huggingface.co/mistralai/Mixtral-8x22B model card"`. |
| **DBRX** | No arxiv paper exists. Released via blog post March 27 2024. No technical report posted since. | Databricks blog. All benchmark scores from embedded blog charts — no numbered table. GSM8K discrepancy: blog chart reads 66.9, press release says 72.8 (different eval protocol). `verified_by = "databricks.com blog post verified"`. |

### Provenance and coverage notes

- Training token counts not reported in papers: Mistral-7B, all Mixtral variants, DeepSeek-R1, Gemma-3.
- GPT-NeoX-20B MMLU (25.0) comes from the HuggingFace Open LLM Leaderboard; the LLaMA-1 paper Table 9 reports 33.6 under a different prompt format. Cross-harness comparison is invalid — use `harness_compare`.
- OPT-175B HellaSwag is not reportable at table-citation quality: the OPT paper's Table 3 is a hate-speech classification table; HellaSwag appears only in appendix bar charts.
- Some `INTRODUCES` claims are re-introductions in later branches; the justification lives on the claim as `lineage_justification`.
- Benchmark coverage: MMLU is near-universal for post-2022 models. HumanEval and GSM8K are sparse for pre-2023 models (era-appropriate — those benchmarks did not exist yet).
