# Stub resolution log

Historical log of how `seed/seed.json` reached zero stubs. **As of 2026-05-16
there are zero stubs left — all 86 models carry at least one quote-anchored
architectural claim.** This document exists to record the cleanup process and
the lessons that fed back into the curation pipeline. It is not a list of
outstanding issues.

## Final tally

| Phase | Action | Count |
|---|---|---|
| Started | claimed models | 32 |
| Started | stubs | 74 |
| Upgraded via paper fetch (ar5iv HTML) | stubs to claimed | 27 |
| Upgraded via HF model card / blog post | stubs to claimed | 20 |
| Deleted (fake / non-existent / unreachable) | stubs | 20 |
| Final | claimed models | 86 |
| Final | stubs | **0** |
| Final | total claims | 337 |
| Final | components | 45 (was 39; +6 multimodal) |
| Final | papers | 108 (was 90; +18 new arxiv + HF/blog sources) |

## Models added via HF / blog non-arxiv sources

The following models had **no arxiv paper** for their release. Their seed entries
were re-pointed at official HuggingFace model cards or lab blog posts that are
listed in `KNOWN_NON_ARXIV` in `scripts/validate_arxiv.py`:

| Model | Source ID | Source URL |
|---|---|---|
| Llama-3.2-1B / 11B / 90B | `meta-llama-3-2-2024` | huggingface.co/meta-llama/Llama-3.2-1B |
| Mistral-Small | `hf-mistral-small-instruct-2409` | huggingface.co/mistralai/Mistral-Small-Instruct-2409 |
| Mistral-Large | `hf-mistral-large-instruct-2407` | huggingface.co/mistralai/Mistral-Large-Instruct-2407 |
| Mathstral-7B | `hf-mathstral-7b-v01` | huggingface.co/mistralai/Mathstral-7B-v0.1 |
| Command-R / Command-R-Plus | `hf-c4ai-command-r-v01` | huggingface.co/CohereForAI/c4ai-command-r-v01 |
| Arctic | `hf-snowflake-arctic-instruct` | huggingface.co/Snowflake/snowflake-arctic-instruct |
| Vicuna-13B-v1.5 | `hf-vicuna-13b-v1-5` | huggingface.co/lmsys/vicuna-13b-v1.5 |
| OpenLLaMA-7B-v2 | `hf-open-llama-7b-v2` | huggingface.co/openlm-research/open_llama_7b_v2 |
| Aya-23-8B | `hf-aya-23-8b` | huggingface.co/CohereForAI/aya-23-8B |
| Qwen1.5-7B / 14B / 72B | `hf-qwen1-5` | huggingface.co/Qwen/Qwen1.5-7B |
| CodeQwen1.5-7B | `hf-codeqwen1-5-7b` | huggingface.co/Qwen/CodeQwen1.5-7B |
| SeaLLM-7B | `hf-seallm-7b-v2` | huggingface.co/SeaLLMs/SeaLLM-7B-v2 |
| Alpaca-7B | `hf-stanford-alpaca-7b` | huggingface.co/tatsu-lab/alpaca-7b-wdiff |
| Swallow-13B | `hf-swallow-13b-hf` | huggingface.co/tokyotech-llm/Swallow-13b-hf |
| Dbrx-Instruct | `databricks-dbrx-2024` | databricks.com/blog/introducing-dbrx-new-state-art-open-llm |

These entries use `verified_by = "official HuggingFace model card"` or
`"databricks.com blog post verified"` per the existing taxonomy in
`scripts/validate.py::ALLOWED_VERIFIED_BY`.

## Stubs deleted (20 total)

### Fabricated models (no real public release)

These appeared to be hallucinated entries when the seed was first populated:

| Stub | Reason |
|---|---|
| Mistral-8x3B | No such Mistral release exists (Mistral has 7B; Mixtral has 8x7B and 8x22B) |
| Baichuan2-53B-Chat | Baichuan 2 paper documents 7B and 13B only |
| LegalLlama-13B | No public model exists with this name; cited arxiv was about branching random walks |
| KoLlama-13B | No public model exists; cited arxiv was about RIS communication |
| AFRILM-13B | No public model exists; cited arxiv was about synthetic feedback alignment |
| Indic-LLM-13B | No public model exists; cited arxiv was about airfoil design |
| GigaVerbo-7B | Brazilian academic LM; no architectural specification we can verify |
| Tucano-13B | Real Tucano series tops out at ~2.4B — no 13B variant exists |

### Unreachable models (no usable primary source)

| Stub | Reason |
|---|---|
| Qwen1 | Only ar5iv abstract available; redundant given Qwen-2.5 is already in seed |
| OLMo-13B | Not documented in OLMo paper (it covers 1B/7B); duplicate of OLMo-2-13B already in seed |
| OLMo-70B | Never released as part of OLMo or OLMo-2 family |
| PMC-LLaMA-13B | Only ar5iv abstract; LoRA medical fine-tune with no extractable arch quotes |
| FinGPT-13B | Cited paper is a framework, not a 13B release |
| Meditron-70B | Only ar5iv abstract available |
| HyperCLOVA-X-22B | NAVER closed model; no public arch documentation we can quote |
| OpenCALM-7B | CyberAgent Japanese LM; no clear architectural HF documentation |
| Swallow-13B (early) | Re-sourced; see HF source table above |
| ruGPT-3.5-13B | SberAI deprecated; no current architectural source |
| YaLM-100B | Yandex deprecated 2022 model; no current architectural source |
| Mistral-Saba-24B | Mistral commercial regional model; no public architectural specification |
| LLaVA-NeXT-34B | No arxiv paper; architecturally a LLaVA-1.5 derivative |

## Lessons that fed back into the pipeline

1. **arxiv format validators only check the *format*, not that the paper is
   about the cited model.** Future seeding should add a "model name appears in
   paper title" sanity check at curation time, or require a human-verified
   quote upfront.
2. **Some real model families have no arxiv release.** Treat HF model cards
   and lab blog posts as first-class sources via `KNOWN_NON_ARXIV` and the
   appropriate `verified_by` taxonomy.
3. **Variant-of-base entries duplicate easily.** Llama-3.1 vs Llama-3, OLMo-13B
   vs OLMo-2-13B were both bitten by duplicate entries with subtly different
   arxiv IDs. A future schema-level dedupe based on `(org, name family,
   params_total_B)` would have caught these earlier.
