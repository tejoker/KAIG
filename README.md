# KAIG Atlas — Knowledge Artifact Innovation Graph

KAIG is the open, verifiable commit history of LLM architecture: every model release is a commit, every architecture change is a diff, and every claim links back to exact evidence.

It is a component-level diff tracker for open-source LLMs. Every architectural decision traces to a paper section and verbatim quote.

**Community trust line:** We automate the search, not the truth. Discovery scales with agents; trust scales with schema, quotes, validators, CI, and review.

Scope and release boundaries: [docs/SCOPE.md](docs/SCOPE.md)

Git-like graph model and source hierarchy: [docs/GIT_LIKE_GRAPH.md](docs/GIT_LIKE_GRAPH.md)

**What it answers:**
- What components did LLaMA-3 introduce vs reuse vs remove?
- What is the shortest innovation path from Transformer to DeepSeek-V3?
- How fast did RoPE spread across the ecosystem?
- Which architectural choices correlate with high MMLU?

## Scope

32 core models (full claims + verified provenance), 2017–2025:

Transformer → GPT-2 → GPT-3 → LLaMA-1/2/3/4 → Mistral-7B/Nemo → Mixtral-8x7B/8x22B → DeepSeek-LLM/V2/V3/R1 → Gemma-2/3 → Phi-3/4 → Qwen-2.5/3 → OLMo-7B/2 → Falcon-180B → Nemotron-4-340B → BLOOM-176B → GPT-NeoX-20B → Yi-34B → OPT-175B → **Jamba** → **DBRX** → **Code-Llama**

74 additional stub models (metadata only, no architectural claims or benchmark rows).

39 components across: attention, norm, pe, ffn, tokenizer, training_obj, optimizer, data.

## 60-Second KAIG Demo

```bash
make atlas-serve
make frontend-dev
```

Open `http://127.0.0.1:5173`.

Demo path:

1. **Ask:** “What changed from LLaMA-2 to LLaMA-3?”
2. **Explore:** show the model-release-as-commit page and RoPE timeline.
3. **Contribute:** show the Claim PR flow: Model -> Component -> Relation -> Source -> Section -> Quote.
4. **Review queue:** show trust badges: Verified, Needs review, Source discovery only, Benchmark protocol risky.

Command:

```bash
python scripts/atlas.py demo
```

Quote-backed answer: Atlas returns a demo bundle that shows the convergent core,
RoPE timeline, LLaMA-2 to LLaMA-3 diff, DeepSeek-V3 novelty, benchmark-risk
warnings, and source-discovery queue. Every model/component claim is tied to a
section, quote, source URL, and provenance confidence.

Why this matters: KAIG turns model releases into reviewable architecture commits.
You can ask what changed, where the idea came from, who reused it, and what exact
source proves the claim.

Frontend fallback:

```bash
make frontend-dev
```

If the Atlas backend is not running, the frontend still opens with a bundled
judge-safe offline snapshot. For the live dataset, run `make atlas-serve` in a
second terminal.

## Claimed Core Vs Stubs

KAIG deliberately separates evidence-backed releases from roadmap nodes:

- **Core models:** 32 releases have architectural claims, benchmark rows, and
  strict provenance. Use these for demos, findings, and comparisons.
- **Stub models:** 74 releases are metadata-only placeholders. They preserve the
  graph backlog, but they are excluded from claim-backed demo flows.
- **Components:** 39 reusable architecture concepts form the shared vocabulary
  for diffs and timelines.
- **Rule:** no section plus verbatim quote means no architectural claim.

## Benchmarks And Source Provenance

KAIG stores benchmark rows as source-backed metadata, not as a leaderboard. Each
row keeps protocol context such as `shots`, `harness`, `source`, and
`provenance_confidence`, then `/benchmark-risk` warns when comparisons mix
protocols.

Current benchmark coverage includes:

- **General knowledge / reasoning:** MMLU, MMLU-Pro, MMLU-Redux, MMMLU, BBH,
  AGIEval, C-Eval, CMMLU, GPQA.
- **Math:** GSM8K, MATH, MATH-500, HiddenMath, MGSM.
- **Code:** HumanEval, EvalPlus, MBPP.
- **Commonsense / QA:** HellaSwag, PIQA, WinoGrande, BoolQ, SuperGLUE BoolQ,
  ARC-Easy, ARC-Challenge, OpenBookQA, TruthfulQA, SciQ.
- **Reading / factual QA:** NaturalQuestions, TriviaQA, RACE-Middle, RACE-High,
  DROP, LAMBADA accuracy, LAMBADA perplexity.
- **Translation / bias:** WMT14 BLEU variants, CrowS-Pairs.

Guardrail: KAIG does not claim that a component caused a benchmark gain unless
the slice is protocol-safe. The live `/benchmark-risk` report currently flags
mixed protocols for MMLU, GSM8K, MATH, HellaSwag, WinoGrande, ARC-Challenge,
and GPQA. Queries such as `arch_vs_bench` and `moe_vs_dense` default to a strict
MMLU 5-shot reported non-IT slice; use `--relaxed-benchmark-protocol` only for
exploration.

## Out-of-scope models

The following models are explicitly excluded and will not be added:

| Model family | Reason |
|---|---|
| GPT-4, GPT-4o, o1, o3 | No architecture paper; OpenAI has not published internals |
| Claude 1 / 2 / 3 / 3.5 / 4 | No architecture paper; Anthropic has not published internals |
| Gemini 1 / 1.5 / 2 | No architecture paper; Google DeepMind has not published internals |
| PaLM / PaLM-2 | Architecture partially described but not at component-claim granularity |
| Grok-1.5+ | No architecture paper |

Closed-model scores occasionally appear in benchmark tables to contextualize open-model performance. They are never added as nodes with claims — there is no traceable paper section or quote to anchor to.

## Install

```bash
pip install -r requirements.txt
# or, for editable local use:
pip install -e ".[dev]"
```

## Query layer (SQL via DuckDB)

```bash
python scripts/query.py diff --model LLaMA-3
python scripts/query.py mmlu
python scripts/query.py attn_evolution
python scripts/query.py harness_compare       # MMLU grouped by harness type
python scripts/query.py training_scale        # token counts + RLHF status
python scripts/query.py verified_claims --model Mistral-7B
python scripts/query.py verified_claims --model LLaMA-4 --include-low-confidence
python scripts/query.py moe_vs_dense --relaxed-benchmark-protocol
python scripts/query.py diff --model LLaMA-3 --include-unverified
python scripts/query.py untouched_core        # Components never modified or removed
python scripts/query.py branch_profile --model LLaMA-3
```

By default, claim-driven queries return verified claims and exclude low-confidence provenance. Add `--include-unverified` and/or `--include-low-confidence` to widen scope.

`arch_vs_bench` and `moe_vs_dense` default to protocol-safe slices: MMLU, 5-shot, `reported`, non-IT rows. Add `--relaxed-benchmark-protocol` to disable this guardrail.

All 20 queries:

| Query | Args | Description |
|-------|------|-------------|
| `lineage` | `--model` | Full ancestor chain |
| `diff` | `--model` | All claims for a model |
| `introduces` | `--model` | Components first introduced |
| `removes` | `--model` | Components removed |
| `untouched_core` | — | Components never modified or removed |
| `branch_profile` | `--model` | Change signature by component type |
| `first_use` | `--component` | First model to introduce component |
| `diffusion` | `--component` | Adoption spread over time |
| `claim` | `--model` | Section + verbatim quote for each claim |
| `scale` | — | Param counts over time |
| `mmlu` | — | MMLU scores over time |
| `benchmark` | `--model` | All benchmark scores for a model |
| `bench_vs_params` | — | MMLU vs active params |
| `arch_vs_bench` | — | Components correlated with MMLU |
| `moe_vs_dense` | — | MoE vs dense MMLU stats |
| `lineage_reason` | — | derives_from edges with semantic reason |
| `norm_evolution` | — | Normalization strategy over time |
| `attn_evolution` | — | Attention variant evolution |
| `persistent` | — | Components never removed |
| `harness_compare` | — | MMLU scores by harness type |
| `verified_claims` | `--model` | Claims with verification provenance |
| `training_scale` | — | Training tokens + RLHF status |

## Graph layer (traversal via NetworkX)

```bash
python scripts/graph.py shortest_path --from Transformer --to DeepSeek-V3
python scripts/graph.py adoption_velocity --component rope
python scripts/graph.py component_centrality
python scripts/graph.py innovation_hubs
python scripts/graph.py descendants --model LLaMA-1
python scripts/graph.py lineage_tree --model DeepSeek-V3
python scripts/graph.py branches
python scripts/graph.py release_diff --model LLaMA-3
python scripts/graph.py shared_core --min-orgs 8
python scripts/graph.py release_summary --model DeepSeek-V3
python scripts/graph.py export_dot > kaig.dot && dot -Tpng kaig.dot -o kaig.png
```

## Atlas backend (demo API)

KAIG Atlas wraps the query and graph layers into evidence-backed research reports:

```bash
python scripts/atlas.py ask "what is the convergent core?"
python scripts/atlas.py ask "is DeepSeek-V3 architecturally novel?" --model DeepSeek-V3
python scripts/atlas.py ask "which benchmark protocols are risky?" --format json
python scripts/atlas.py component rope
python scripts/atlas.py compare --base LLaMA-2 --target LLaMA-3
python scripts/atlas.py sources
python scripts/atlas.py curation-prompt --packet deepseek-coder-v2
python scripts/atlas.py models --claimed-only --limit 10
python scripts/atlas.py components --type attention --limit 10
python scripts/atlas.py evidence --model LLaMA-3 --component rope
python scripts/atlas.py demo
python scripts/atlas.py openapi
python scripts/atlas.py serve --host 127.0.0.1 --port 8765
```

HTTP endpoints:

- `GET /health`
- `GET /questions`
- `GET /demo`
- `GET /openapi.json`
- `GET /ask?question=what%20is%20the%20convergent%20core`
- `GET /core?min_orgs=8`
- `GET /models?claimed_only=true&limit=10`
- `GET /components?type=attention&limit=10`
- `GET /evidence?model=LLaMA-3&component=rope`
- `GET /diff?model=LLaMA-3`
- `GET /novelty?model=DeepSeek-V3`
- `GET /component?uid=rope`
- `GET /timeline?component=rope`
- `GET /compare?base=LLaMA-2&target=LLaMA-3`
- `GET /benchmark-risk`
- `GET /sources`
- `GET /curation-prompt?packet=deepseek-coder-v2`
- `POST /ask` with `{"question": "...", "model": "LLaMA-3"}`

Hackathon positioning and demo flow: [docs/HACKNATION_BACKEND.md](docs/HACKNATION_BACKEND.md)

Step-by-step demo script: [docs/HACKNATION_DEMO_SCRIPT.md](docs/HACKNATION_DEMO_SCRIPT.md)

API contract for future UX work: [docs/ATLAS_API.md](docs/ATLAS_API.md)

Backend architecture note: [docs/ATLAS_ARCHITECTURE.md](docs/ATLAS_ARCHITECTURE.md)

Frontend plan: [docs/FRONTEND_PLAN.md](docs/FRONTEND_PLAN.md)

Vercel deployment notes: [docs/VERCEL_DEPLOYMENT.md](docs/VERCEL_DEPLOYMENT.md)

## Tavily source discovery

Tavily is used only to discover candidate sources. It does not write to `seed/seed.json`.

```bash
cp .env.example .env
# fill TAVILY_API_KEY in .env
python scripts/tavily_research.py --model "OLMo-2" --org "AllenAI"
```

The script writes a ranked source packet under `research_packets/`. Review the packet, read approved sources directly, then curate claims following [docs/AUTONOMOUS_CURATION.md](docs/AUTONOMOUS_CURATION.md).

Dry runs write `<model>.dry-run.json` instead of `<model>.sources.json`, so they do not overwrite real discovery packets.

## Claim extraction pipeline

End-to-end paper → reviewed claims workflow:

```bash
# fetch paper, propose claims with quote-anchored extraction
python scripts/extract.py --model LLaMA-3.1-8B

# interactive accept/reject, then merge to seed.json
python scripts/review.py extraction_candidates/llama-3-1-8b.candidates.json --interactive --apply
```

Every proposed quote is re-validated as a verbatim substring of the fetched paper text before it can be applied. Full reference: [docs/EXTRACTION_PIPELINE.md](docs/EXTRACTION_PIPELINE.md).

Stubs with mis-cited or fabricated `arxiv_id` are catalogued in [docs/SUSPICIOUS_STUBS.md](docs/SUSPICIOUS_STUBS.md) for triage (replace with real source or delete).

## Validate

```bash
python scripts/validate.py        # internal consistency
python scripts/validate_arxiv.py  # arxiv ID format (YYMM.NNNNN, month ≤ 12, seq < 35000)
python scripts/validate_arxiv.py --network  # also verify each ID resolves on arxiv.org (slow)
python scripts/validate_packets.py  # Tavily packet structure
```

`validate.py` first validates `seed/seed.json` against `schema/seed.schema.json`, then checks: unique paper/model/claim IDs, component_uid refs, valid rel/architecture/harness enums, strict `verified_by` taxonomy, benchmark schema quality, section + quote present, derives_from reason present, lineage cycle detection, and explicit `lineage_justification` on any re-introduced `INTRODUCES` claim.

`validate_arxiv.py` checks: YYMM month is 01–12, sequence number is plausible (< 35,000), no duplicates. Non-arxiv papers (GPT-1, GPT-2, DBRX) are in `KNOWN_NON_ARXIV` and exempt from format checks.

CI runs both validators plus real-data regression tests on every push/PR via [.github/workflows/ci.yml](.github/workflows/ci.yml).

Convenience targets:

```bash
make test
make validate
make atlas-smoke
make atlas-http-smoke
make atlas-demo
make atlas-serve
make frontend-build
make frontend-dev
```

## Data format

`seed/seed.json` is the source of truth. Structure:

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

`rel` values: `INTRODUCES` | `REUSES` | `MODIFIES` | `REMOVES`

`harness` values: `reported` (from paper) | `lm-eval` (EleutherAI) | `internal`

**Warning:** Cross-harness MMLU comparisons are approximate. `harness_compare` query groups by harness type to surface this.

Large-data maintenance plan: see [docs/DATA_WORKFLOW.md](docs/DATA_WORKFLOW.md) for the recommended path from the current monolithic `seed/seed.json` to smaller reviewed source files plus generated release output.

### Benchmark normalization policy

Use these rules before comparing scores across models:

- Compare only same benchmark and same shot count.
- Compare only within same harness (`reported`, `lm-eval`, `internal`).
- Prefer rows with clearly cited table source (e.g., `Author Year Table N`).
- Include phase label in `source` when available: `(Base model)` or `(IT model)`.
- Treat CoT and non-CoT as different protocols when paper reports both.
- Do not aggregate cross-paper leaderboards from mixed protocols; report per-benchmark slices instead.
- Mark rows as provisional when paper uses custom prompt, custom split, or undisclosed post-processing.

## Contributing

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md). Every claim requires `section` and verbatim `quote` from the paper. No section = not mergeable.

## Known limitations

### Models with no formal arxiv paper

| Model | Situation | Best available source |
|---|---|---|
| **LLaMA-4** | arxiv:2601.11659 was submitted and withdrawn on the same day (Jan 15 2026) by arXiv administrators — it was an unauthorized third-party submission with incorrect authorship, not from Meta. No replacement paper has been posted. | Official benchmark table at llama.com/models/llama-4 and HuggingFace model card for Llama-4-Scout-17B-16E. Claims are sourced from the Meta AI blog (April 5 2025). `verified_by = "Meta blog — arxiv paper withdrawn"` applies. |
| **Mixtral-8x22B** | No arxiv paper exists. Released via blog post on April 17 2024 (mistral.ai/news/mixtral-8x22b). The only Mixtral arxiv paper (2401.04088) covers 8x7B only. | HuggingFace model card + Mistral blog. Architecture sourced from published model config. MMLU 77.3 is community-reported (no official numeric table). `verified_by = "huggingface.co/mistralai/Mixtral-8x22B model card"`. |
| **DBRX** | No arxiv paper exists. Released via blog post (March 27 2024, databricks.com/blog/introducing-dbrx-new-state-art-open-llm). No technical report has been posted subsequently. | Databricks blog post. All benchmark scores are from embedded blog charts — no numbered table exists. GSM8K discrepancy: blog chart reads 66.9, press release says 72.8 (likely different eval protocol). `verified_by = "databricks.com blog post verified"`. |

### Provenance and coverage notes

- Training token counts not reported in papers: Mistral-7B, all Mixtral variants, DeepSeek-R1, Gemma-3.
- GPT-NeoX-20B MMLU score (25.0) is from the HuggingFace model card Open LLM Leaderboard; the LLaMA-1 paper (Table 9) reports 33.6 under a different prompt format. Cross-harness comparison is invalid — use `harness_compare` query.
- OPT-175B HellaSwag is not reportable at table-citation quality: the OPT paper's Table 3 is a hate-speech classification table, not a HellaSwag table. HellaSwag results appear only as bar charts in the appendix figures.
- Some `INTRODUCES` claims are re-introductions in later branches; the justification lives on the claim as `lineage_justification`.
- 74 stub models carry metadata but no architectural claims or benchmark rows. They appear as isolated graph nodes, preserved for future curation.
- Benchmark coverage: MMLU is near-universal for post-2022 models. HumanEval/GSM8K sparse for pre-2023 models (era-appropriate — those benchmarks did not yet exist for GPT-2/Transformer).
