# v0.9.0 — Quote-anchored provenance, 116 models, autonomous-extraction-ready

First public, citeable release. Dataset is publication-grade in terms of
provenance enforcement; coverage and benchmark depth are honestly limited
and tracked under "Known limitations".

## Highlights

- **Schema v0.9** adds `alias_of` on models plus `vision` and `multimodal`
  component types; six multimodal components reclassified.
- **Aliasing pass** converted four mechanical RLHF/instruct variants
  (Llama-2-13B-Chat, Llama-2-70B-Chat, Yi-34B-Chat, Dbrx-Instruct) from
  duplicate claim nodes to `alias_of` pointers; 319 informative claims
  retained after dropping 18 carried-forward `REUSES`.
- **Lineage cleanup** removed or fixed seven broken `derives_from` edges
  (Qwen1.5-7B/14B/72B, Qwen-VL-Chat, Minerva-62B, CodeQwen1.5-7B,
  InstructBLIP-13B re-parented to Vicuna-13B-v1.5).
- **Tests** grew from 16 to 82 default tests plus 4 network-marked tests;
  new suites cover extraction, review, golden extraction, paper URL
  resolution, novelty, and `alias_of`.
- **Extraction pipeline** documented end-to-end in
  `docs/EXTRACTION_PIPELINE.md`; every proposed quote is re-validated as a
  verbatim substring of the fetched paper text before merge.

## Dataset snapshot

Counts derived from `seed/seed.json` at release time.

| Entity | Count |
|---|---:|
| Models (total) | 116 |
| Models (claimed) | 96 |
| Models (aliased) | 20 |
| Claims | 434 |
| Components | 64 |
| Source papers | 136 |
| Organizations | 31 |

## Schema additions in v0.9

- `models[].alias_of` — string pointing to the canonical model UID when a
  release is a mechanical variant (e.g. RLHF/instruct fine-tune) with no
  architectural delta. Aliased models carry no `claims`.
- Component `type` vocabulary extended with `vision` and `multimodal` to
  cover vision encoders, cross-modal connectors, and robotics action heads.
- Component vocabulary expanded from 45 to 64 entries.

## Known limitations / next steps

- **Benchmark coverage is 38%** (36 of 96 claimed models carry
  `benchmark_protocols`). Backfill is in progress for post-2023 models with
  reproducible harness metadata.
- **Autonomous-API extraction run is blocked on an API key** for the
  Tavily-driven source-discovery path documented in
  `docs/AUTONOMOUS_CURATION.md`. The deterministic offline pipeline in
  `scripts/extract.py` plus `scripts/review.py` is fully functional.
- **25 orphan components** (cited only by withdrawn or aliased nodes after
  the lineage cleanup) are being repaired in a parallel pass; they do not
  affect the validators but will be addressed before v1.0.
- **Closed-model gap** is permanent by policy: GPT-4 family, Claude family,
  Gemini family, and Grok-1.5+ have no architecture papers and stay out of
  scope. They appear in benchmark rows only, never as claim-bearing nodes.

## Reproduction

```bash
pip install -e ".[dev]"
.venv/bin/python scripts/validate.py
.venv/bin/python scripts/query.py claim --model LLaMA-3
```

Full CLI: `python scripts/query.py --help` and
`python scripts/atlas.py --help`.

## Citation

Citation metadata lives in [CITATION.cff](CITATION.cff). The maintainer
field is a placeholder pending the public-repo owner; please update before
publishing the tag.
