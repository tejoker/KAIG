# Morning Handoff

## What Changed Overnight

Backend:

- Added model and component catalog reports to `scripts/atlas.py`.
- Added `python scripts/atlas.py models`, `python scripts/atlas.py components`,
  and `python scripts/atlas.py openapi`.
- Added direct quote-backed evidence lookup via `python scripts/atlas.py evidence`.
- Added one-command demo bundle via `python scripts/atlas.py demo`.
- Added curation prompt generation via `python scripts/atlas.py curation-prompt`.
- Added `/models`, `/components`, `/evidence`, and `/openapi.json` HTTP endpoints.
- Added Atlas backend smoke checks to `.github/workflows/ci.yml`.
- Added `scripts/validate_packets.py` and wired it into CI/Makefile.
- Packet validation now rejects official HuggingFace/GitHub classifications when
  the repository owner does not match the expected organization.
- Added `scripts/atlas_http_smoke.py` and wired it into CI/Makefile.
- Added source-packet review reports to `scripts/atlas.py`.
- Added `python scripts/atlas.py sources`.
- Added `/sources` HTTP endpoint.
- Added review flags for candidate sources that need official ownership checks.
- Kept Atlas reports evidence-oriented and caveat-heavy.

Discovery:

- Generated additional Tavily source packets without reading or printing `.env`.
- Regenerated all source packets after tightening official-owner classification.
- Updated Tavily dry-run output to use `<model>.dry-run.json` so real packets are
  not overwritten.
- Wrote only `research_packets/*.sources.json`.
- Did not edit `seed/seed.json`.

Docs:

- Added `docs/ATLAS_API.md`.
- Added `docs/ATLAS_ARCHITECTURE.md`.
- Added `docs/GIT_BOOTSTRAP.md`.
- Added `docs/HACKNATION_DEMO_SCRIPT.md`.
- Added `schema/atlas_report.schema.json`.
- Added and updated `docs/SOURCE_DISCOVERY_QUEUE.md`.
- Updated `docs/OVERNIGHT_BACKEND_HANDOFF.md`.
- Added `Makefile` convenience targets for tests, validation, and Atlas demos.

## New Source Packets

- `research_packets/falcon-40b.sources.json`
- `research_packets/falcon-7b.sources.json`
- `research_packets/command-r.sources.json`
- `research_packets/phi-1.sources.json`
- `research_packets/phi-2.sources.json`
- `research_packets/phi-3-5-moe.sources.json`
- `research_packets/llama-3-1.sources.json`
- `research_packets/qwen1.sources.json`
- `research_packets/qwen1-5.sources.json`
- `research_packets/deepseek-coder-v2.sources.json`

Existing packets:

- `research_packets/olmo-2.sources.json`
- `research_packets/mistral-nemo-12b.sources.json`

## Commands To Try

```bash
python scripts/atlas.py core
python scripts/atlas.py component rope
python scripts/atlas.py compare --base LLaMA-2 --target LLaMA-3
python scripts/atlas.py novelty --model DeepSeek-V3
python scripts/atlas.py benchmark-risk
python scripts/atlas.py sources
python scripts/atlas.py curation-prompt --packet deepseek-coder-v2
python scripts/atlas.py models --claimed-only --limit 10
python scripts/atlas.py components --type attention --limit 10
python scripts/atlas.py evidence --model LLaMA-3 --component rope
python scripts/atlas.py demo
python scripts/atlas.py openapi
python scripts/validate_packets.py
make atlas-smoke
make atlas-http-smoke
```

## Verification

Last known good:

```bash
python -m unittest discover -s tests
```

Passed with 12 tests and seed validation.

`ruff` is not installed in the active Python environment, so `python -m ruff`
cannot run yet.

## Caution

The git repository has no initial commit yet, so all files appear untracked.
Do not assume `git status` separates new overnight work from baseline project
files until an initial commit exists.

Tavily packet snippets are not evidence. Use them to find primary/official
sources, then read those sources directly before editing `seed/seed.json`.
