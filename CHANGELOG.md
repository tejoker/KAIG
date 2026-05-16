# KAIG Changelog

Tracks dataset evolution and pipeline milestones. Reverse-chronological;
each section anchored to one or more commit SHAs (`git log --oneline | head`).

## 2026-05-16 — AAA hardening pass

Coordinated five-agent push to raise the repo to a publication-grade level.

- **Schema**: added `alias_of` field on models and `vision` / `multimodal`
  component types. Six multimodal components reclassified.
- **Aliasing**: four mechanical RLHF/instruct variants converted from
  duplicate nodes to `alias_of` pointers (Llama-2-13B-Chat, Llama-2-70B-Chat,
  Yi-34B-Chat, Dbrx-Instruct). 319 informative claims left after dropping
  18 carried-forward REUSES.
- **Lineage cleanup**: seven broken `derives_from` edges dropped or fixed
  (Qwen1.5-7B/14B/72B, Qwen-VL-Chat, Minerva-62B, CodeQwen1.5-7B pointed
  forward in time; InstructBLIP-13B re-parented to Vicuna-13B-v1.5).
- **Benchmarks**: 24 verified rows added to LLaMA-3.1-8B/70B/405B (Llama 3
  paper Table 2), Phi-3-Small (Phi-3 paper), Qwen2-57B-A14B (Qwen2 paper).
  Each row has shots / harness / quoted source / provenance.
- **Tests**: 16 → 82 default + 4 network. New: test_extract (23), test_review
  (17), test_extract_golden (4 offline + 1 network), test_paper_urls (3
  offline + 2 network), test_extract_integration (1 network),
  test_novelty (13), test_alias_of (6).
- **CI**: `.github/workflows/ci.yml` split into validate + tests jobs;
  `.github/workflows/nightly.yml` runs network-marked tests daily.
- **NOVELTY.md**: auto-generated novelty/diff report via
  `scripts/novelty.py`. 46 architecturally-novel, 36 alias candidates,
  4 already aliased.
- **FINDINGS.md**: regenerated against current seed (RoPE 15 orgs, RMSNorm
  13 orgs, GQA 12 orgs, SwiGLU 12 orgs, Decoder-Only 19 orgs).
- **Docs**: README trimmed 368 → 114 lines with new "Why KAIG vs HF/PWC"
  section. Nine stale docs deleted (HACKNATION/MORNING_HANDOFF/etc).
  SUSPICIOUS_STUBS.md renamed to STUB_RESOLUTION_LOG.md.
- **Frontend**: snapshot regenerator (`frontend/scripts/build-snapshot.py`),
  dynamic counts derived from data, two demo screenshots
  (`frontend/docs/screenshot-home*.png`).

## 2026-05-16 — Zero-stubs milestone

Three commits this day brought the graph from 32 claimed + 74 stubs to 86
fully-claimed models with 337 verified claims.

- **86 claimed models** (was 32)
- **337 claims** (was 206)
- **+27 stub upgrades** via paper extraction (scripts/extract.py +
  scripts/review.py pipeline)
- **+20 stub upgrades** via HuggingFace model cards and official lab blogs
- **+6 multimodal components** added to the vocabulary (vision encoders,
  cross-modal connectors, robotics action heads)
- **-20 entries deleted**: fakes (un-citable) and unreachable papers
- **45 components** (was 39)
- **108 papers** (was 90)

Anchored commits:

- `c686ae6` — Eliminate all stubs: 47 -> 0 via multimodal vocab, HF/blog
  sources, deletions
- `f914592` — Upgrade 10 more stubs via pipeline + reference pipeline in README
- `3e1342e` — Add extraction pipeline + upgrade 17 stub models to verified
  claims

## 2026-04-26 — Original seed

Initial public dataset.

- **32 claimed + 74 stubs** = 106 models
- **39 components**
- **90 papers**
- Provenance restricted to verifiable sources: `ar5iv HTML`, `PDF direct
  download verified`, plus a small allowlist of vendor blogs and HuggingFace
  model cards.

Anchored commit:

- `021924d` — initial push
