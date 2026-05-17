---
license: cc-by-sa-4.0
license_name: cc-by-sa-4.0
language:
  - en
pretty_name: KAIG — Knowledge Artifact Innovation Graph
size_categories:
  - 1K<n<10K
task_categories:
  - text-classification
  - other
tags:
  - llm
  - knowledge-graph
  - architecture
  - provenance
  - transformer
  - mixture-of-experts
  - state-space-models
configs:
  - config_name: models
    data_files:
      - split: train
        path: data/models.parquet
  - config_name: components
    data_files:
      - split: train
        path: data/components.parquet
  - config_name: papers
    data_files:
      - split: train
        path: data/papers.parquet
  - config_name: claims
    data_files:
      - split: train
        path: data/claims.parquet
  - config_name: benchmark_protocols
    data_files:
      - split: train
        path: data/benchmark_protocols.parquet
---

# KAIG — Knowledge Artifact Innovation Graph

KAIG is a component-level diff tracker for open-source large language model architectures. Every model release is treated as a commit, every architectural change as a diff, and every claim is anchored to a paper section and verbatim quote that has been validated by CI. This HuggingFace dataset mirrors the canonical `seed/seed.json` source of truth from the [GitHub repository](https://github.com/tejoker/KAIG) as five Parquet tables.

## Dataset structure

Five configs, one split each (`train`). All rows come from `seed/seed.json` v0.9.0.

| Config | Rows | Description |
|---|---:|---|
| `papers` | 137 | Source papers / model cards / blog posts (`arxiv_id`, `title`, `year`, `authors` as semicolon-joined string, `url`, `org`, `note`). |
| `components` | 67 | Reusable architectural components (`uid`, `name`, `type`, `description`, `introduced_in`, `params` as JSON string). |
| `models` | 116 | Model releases 2017–2025 (`name`, `year`, `org`, `params_total_B`, `params_active_B`, `context_length`, `arxiv_id`, `architecture`, `license`, `training_tokens_B`, `training_rlhf`, `training_sources` joined, `derives_from` as JSON, `alias_of`). |
| `claims` | 435 | Quote-anchored component claims (`model_name`, `uid`, `rel`, `component_uid`, `arxiv_id`, `section`, `table`, `quote`, `verified_at`, `verified_by`, `lineage_justification`). |
| `benchmark_protocols` | 368 | Benchmark scores with protocol metadata (`model_name`, `benchmark`, `shots`, `harness`, `source`, `score`, `provenance_confidence`, `provenance_note`). |

`rel` values in `claims`: `INTRODUCES` | `REUSES` | `MODIFIES` | `REMOVES`. `harness` values in `benchmark_protocols`: `reported` | `lm-eval` | `internal`. Cross-harness MMLU comparisons are approximate; treat mixed-harness pairs as not directly comparable.

## Key statistics

- 116 models total: 93 claimed + 23 aliased pointers
- 67 reusable components across attention, norm, pe, tokenizer, ffn, training_obj, optimizer, data, arch, ssm, vision, multimodal types
- 435 claims, every one with a verbatim paper quote and an explicit `verified_at` / `verified_by`
- 137 source papers, 34 organizations
- 368 benchmark rows, roughly 80 percent coverage on the post-2022 dense lineage for MMLU
- Autonomous extraction pipeline: macro F1 0.73 on a 6-paper blind eval (PIPELINE_TRIAL.md in repo), up from 0.27 after one prompt iteration
- 95 pytest tests passing; four CI validators (`validate.py`, `validate_arxiv.py`, `validate_packets.py`, `validate_claims.py`) run on every push

## Honest positioning vs HuggingFace model cards and PapersWithCode

KAIG does not compete on coverage. PapersWithCode lists more models. HuggingFace `config.json` gives exact parameter counts. Neither enforces quote-anchored architectural provenance — every KAIG claim ships with `section`, verbatim `quote`, `verified_at`, and `verified_by`, all validated by CI. That makes KAIG the right tool only when the question is "where exactly is the evidence" or "how did this design choice spread across labs".

| Need | Use | KAIG |
|---|---|---|
| Param count of model X | HuggingFace `config.json` | Use HF |
| List all models that use GQA | PapersWithCode / HF search | KAIG `claims` config, filter `component_uid == "grouped-query-attention"` |
| Did LLaMA-3 introduce or reuse RoPE — show paper section and verbatim quote | KAIG | KAIG `claims` config, filter on `model_name` and `component_uid` |
| How fast did SwiGLU spread across orgs after 2023 | KAIG | Join `claims` with `models` on `model_name`, group by `org` and `year` |
| Which components correlate with high MMLU at a fixed size | KAIG | Join `benchmark_protocols` + `claims` + `models` |

This is a methodology contribution on 116 models, not a comprehensive atlas, and it is not a leaderboard.

## Example: load the dataset

```python
from datasets import load_dataset

models = load_dataset("tejoker/kaig", "models", split="train")
claims = load_dataset("tejoker/kaig", "claims", split="train")
papers = load_dataset("tejoker/kaig", "papers", split="train")
components = load_dataset("tejoker/kaig", "components", split="train")
benchmarks = load_dataset("tejoker/kaig", "benchmark_protocols", split="train")

# Find every model that adopts grouped-query-attention, with the verbatim quote
import pandas as pd
df = claims.to_pandas()
gqa = df[df.component_uid == "grouped-query-attention"]
print(gqa[["model_name", "rel", "section", "quote", "verified_by"]].head())
```

A runnable version of the same example, including a `__main__` block that prints sample rows, is shipped as [`load_kaig.py`](./load_kaig.py) alongside this card.

## Example: SQL-style joins with DuckDB

```python
import duckdb
con = duckdb.connect()
con.execute("""
  SELECT m.name, m.year, m.org, c.rel, c.section, c.quote
  FROM 'data/models.parquet' m
  JOIN 'data/claims.parquet' c ON m.name = c.model_name
  WHERE c.component_uid = 'rope'
  ORDER BY m.year
""").fetchdf()
```

## Provenance discipline

Every claim carries:

- `section` — the paper section the quote is from (for example `§3.2.2`)
- `quote` — verbatim string that must appear as a substring of the fetched paper text; CI rejects merges where this no longer holds
- `verified_at` — ISO date the quote was last checked
- `verified_by` — controlled vocabulary of evidence sources (`ar5iv HTML`, `PDF direct download verified`, `official HuggingFace model card`, `official lab blog post`, and a few model-specific paper-withdrawn cases)
- `lineage_justification` — required on re-introduced `INTRODUCES` claims so the reader can see why a model claims to "introduce" something its parent already used (typically a branch divergence)

A claim that loses its verbatim substring fails CI on the next push. That is the core discipline KAIG enforces.

## Limitations

- 23 of the 116 model rows are aliases (`alias_of` populated) that point to the canonical entry rather than carrying their own claims. They exist so cross-references resolve.
- Approximately 43 alias candidates across the seed are still unaliased — these are upstream-model variants where a parent record exists but the variant has not yet been resolved to it. See repo issues / `STUB_RESOLUTION_LOG.md`.
- Approximately 27 model rows are orphans in the lineage graph (no `derives_from` parent). Most are early standalone releases (2017–2019) where attribution to a single ancestor is genuinely ambiguous; this is documented rather than papered over.
- Out of scope by design: closed-source families (GPT-4 / GPT-4o / o-series, Claude 1–4, Gemini 1–2, PaLM, Grok 1.5+). No architecture paper exists at component-claim granularity, so they would not pass the quote-anchored validators. Their benchmark scores occasionally appear in `benchmark_protocols` to contextualize open-model performance but they never become nodes with claims.
- Autonomous extraction was at macro F1 0.27 on the first prompt (3-paper trial, 2026-05-16) and is at macro F1 0.73 on the second prompt (6-paper trial, 2026-05-17). The improvement came from one explicit prompt iteration (REUSES variant c, sharper INTRODUCES, anti-overclaim list, worked example). Quote fidelity stayed at 1.00 across all 52 extracted claims in the v2 trial. See PIPELINE_TRIAL.md in the repo.
- Benchmark coverage skews to post-2022 models for MMLU; HumanEval and GSM8K are sparse for pre-2023 models because those benchmarks did not exist yet.
- Some benchmark sources are blog charts or model cards, not numbered paper tables; `provenance_confidence` flags those as `medium` or `low` with an explicit `provenance_note`.

## License

The curated metadata (this dataset) is under [CC-BY-SA-4.0](./DATA-LICENSE). The verbatim quotes inside `claims.quote` are excerpts from copyrighted academic papers included under a fair-use / fair-dealing claim for architectural provenance documentation, research, and commentary — see DATA-LICENSE for the full statement and the rightsholder contact path. The code in the upstream repository is separately licensed under MIT.

## Citation

Use the metadata in [CITATION.cff](https://github.com/tejoker/KAIG/blob/main/CITATION.cff) in the upstream repository. The bibtex form is generated from that file.

## Links

- Source repository: <https://github.com/tejoker/KAIG>
- Release notes: <https://github.com/tejoker/KAIG/blob/main/RELEASE_NOTES_v0.9.0.md>
- Empirical findings: <https://github.com/tejoker/KAIG/blob/main/FINDINGS.md>
- Novelty diff per model: <https://github.com/tejoker/KAIG/blob/main/NOVELTY.md>
- Extraction pipeline trial: <https://github.com/tejoker/KAIG/blob/main/PIPELINE_TRIAL.md>
