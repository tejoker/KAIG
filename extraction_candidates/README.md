# extraction_candidates/

Output of the extraction pipeline. Each file is one reviewer-ready packet
derived from a paper or model card. See
[`docs/EXTRACTION_PIPELINE.md`](../docs/EXTRACTION_PIPELINE.md) for the full
flow (`scripts/extract.py` -> validate -> `scripts/review.py` -> `seed.json`).

## Layout

- **Top level** -- pending review. Reviewer has not (yet) merged these into
  `seed/seed.json`, or has explicitly deferred them.
- **`applied/`** -- candidates already merged into `seed.json`. Kept as audit
  trail; safe to consult for provenance but no longer actionable.
- **`_aaa_*/`** -- live patch workspaces (benchmarks, lineage, singletons,
  pipeline trials). Active scratch; gitignored.

## File types

- `<slug>.candidates.json` -- new-model packet (model + claims + benchmarks).
- `<slug>.prompt.txt` -- saved LLM prompt for that candidate; pure audit.
- `<slug>-alias.json` -- reviewer recommendation that `<slug>` is an alias of
  another model. Top-level means rejected or not yet applied.
- `<slug>-enrichment.candidates.json` -- extra claims for a model already in
  `seed.json`.

## Workflow

1. Pipeline emits a packet under `extraction_candidates/`.
2. Run `scripts/review.py <packet>` to inspect; apply merges into `seed.json`.
3. On successful apply, move the packet to `applied/` (TODO: have
   `review.py` do this automatically; today it's manual via `git mv`).

Anything that lingers top-level for more than one review cycle is either
pending deeper investigation or has been explicitly rejected; check
`alias_of` / claims in `seed.json` for the canonical state.
