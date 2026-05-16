# KAIG Extraction Pipeline

End-to-end pipeline for turning an arxiv paper into reviewed, quote-anchored
claims that merge into `seed/seed.json`.

## Components

- **`scripts/extract.py`** — fetches a paper (ar5iv HTML, falling back to the
  arxiv abstract), builds an extraction prompt, calls Claude, validates each
  proposed claim's quote against the fetched source text, and writes a candidate
  packet to `extraction_candidates/<slug>.candidates.json`.
- **`scripts/review.py`** — pretty-prints candidates, supports interactive
  accept/reject/edit and a non-interactive `--auto-accept-passing` mode, then
  merges accepted candidates into `seed/seed.json` with an automatic backup
  (`seed/seed.json.bak`) and re-runs the validators.

## Quickstart

```bash
# 1. Configure
echo "ANTHROPIC_API_KEY=sk-ant-..." >> .env

# 2. Extract candidates for one model
python scripts/extract.py --model LLaMA-3.1-8B
# -> writes extraction_candidates/llama-3-1-8b.candidates.json

# 3a. Inspect (no changes)
python scripts/review.py extraction_candidates/llama-3-1-8b.candidates.json

# 3b. Interactive accept/reject
python scripts/review.py extraction_candidates/llama-3-1-8b.candidates.json \
    --interactive --apply

# 3c. Batch auto-accept whatever passed validation
python scripts/review.py extraction_candidates/llama-3-1-8b.candidates.json \
    --auto-accept-passing --apply
```

After `--apply`, both `scripts/validate.py` and `scripts/validate_arxiv.py`
run automatically. If either fails, restore with:

```bash
cp seed/seed.json.bak seed/seed.json
```

## Discipline guarantees

The pipeline enforces these invariants:

1. **Verbatim quotes only.** Every claim quote is checked as a
   whitespace-normalized substring of the fetched paper text. Paraphrases fail
   validation and are auto-rejected.
2. **Known component vocabulary.** `component_uid` must be in `seed.json`'s
   components list, or the candidate must set `proposed_new_component=true`
   with a fully-specified `proposed_component` object.
3. **Relationship taxonomy.** `rel` must be one of
   `INTRODUCES | REUSES | MODIFIES | REMOVES`.
4. **Provenance taxonomy.** `verified_by` is restricted to the set defined in
   `scripts/validate.py::ALLOWED_VERIFIED_BY`. The default for ar5iv-fetched
   papers is `"ar5iv HTML"` (high confidence).
5. **Lineage hygiene.** If `INTRODUCES` is asserted for a component already
   introduced by an ancestor, the seed-level validator rejects unless a
   `lineage_justification` is added.

## Without an API key (offline / dry-run)

The extractor supports `--dry-run`, which fetches the paper and writes the
exact prompt that would have been sent to Claude. You can then drive the
extraction manually (e.g. via Claude Code or a different LLM) and produce the
candidates file in the same JSON shape. The `validate_candidates` helper
function in `scripts/extract.py` will still re-verify quotes after manual
edit.

```bash
python scripts/extract.py --model DeepSeek-Coder-V2-236B --dry-run
# -> writes extraction_candidates/deepseek-coder-v2-236b.candidates.json (dry-run shell)
# -> writes extraction_candidates/deepseek-coder-v2-236b.prompt.txt (prompt audit)
```

## Schema of `<slug>.candidates.json`

```jsonc
{
  "model": "LLaMA-3.1-8B",
  "arxiv_id": "2407.21783",
  "generated_at": "2026-05-16T...Z",
  "extraction_model": "claude-opus-4-5",
  "paper_source": "ar5iv HTML",
  "paper_url": "https://ar5iv.labs.arxiv.org/html/2407.21783",
  "paper_text_chars": 237259,
  "candidates": {
    "model": "LLaMA-3.1-8B",
    "arxiv_id": "2407.21783",
    "parent_models": ["LLaMA-3"],
    "training_data": { "tokens_B": 15000, "rlhf": true, "sources": [...] },
    "context_length": 131072,
    "params_total_B": 8.0,
    "params_active_B": 8.0,
    "claims": [
      {
        "rel": "REUSES",
        "component_uid": "grouped-query-attention",
        "proposed_new_component": false,
        "proposed_component": null,
        "section": "§3.2",
        "quote": "We use grouped query attention (GQA; ainslie2023gqa) with 8 key-value heads...",
        "confidence": "high",
        "reasoning": "Table 3 confirms 8 KV heads across all sizes.",
        "decision": "accept",                  // set by reviewer
        "validation": { "passed": true, "issues": [] }
      }
    ],
    "benchmark_rows": [],
    "notes": "..."
  }
}
```

## Known failure modes and mitigations

- **ar5iv rendering quirks.** Math fragments are rendered as e.g. `444 queries
  sharing 111 key` (triple-repeated digits) because `\(4\)` becomes `444` in
  the HTML walk. Quote against the *fetched* text, not the original PDF.
- **Cited-year format drift.** Papers may render citations as `(Foo, 2017)` or
  `(Foo, [2017])` depending on the source. Always copy the rendered version.
- **No ar5iv HTML.** Some papers (e.g. PMC-LLaMA, Meditron, GigaVerbo) lack an
  ar5iv build. The pipeline falls back to the abstract page; expect very few
  claims to pass validation in that mode.
- **Wrong arxiv ID in seed.** Some stub model entries were originally seeded
  with arxiv IDs that did not actually point at the model's paper. The cleanup
  history is in `docs/STUB_RESOLUTION_LOG.md`; all such mismatches have been
  resolved (zero stubs remain as of 2026-05-16).

## What the pipeline does NOT do

- **Causal claims.** No ablation runs; component-vs-benchmark correlations stay
  as hypotheses (see `FINDINGS.md` Finding 4 for the existing discipline).
- **Multi-source aggregation.** One paper per extraction. Cross-validation
  against HuggingFace model cards or GitHub configs is a manual review step.
- **Vision/robotics encoders.** The current component vocabulary is text-LLM
  focused. Multimodal models (LLaVA, Qwen-VL, Kosmos-2, RT-1/2) need new
  component definitions before they can be extracted cleanly.
