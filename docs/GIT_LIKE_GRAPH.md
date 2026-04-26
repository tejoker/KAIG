# Git-Like Graph Model

KAIG should feel like a Git history for open LLMs, but the graph needs two different kinds of ancestry:

- **Model lineage**: explicit `DERIVES_FROM` edges between model releases.
- **Technique adoption**: component claims showing which models use, modify, or remove a method.

Do not turn every shared technique into a parent model. RoPE, RMSNorm, SwiGLU, GQA, MoE, tokenizer choices, and training objectives are component-level diffs, not lineage edges.

## Git Analogy

| Git concept | KAIG concept |
|---|---|
| repository root | Transformer / decoder-only Transformer baseline |
| branch | model family or lab lineage |
| commit | model release |
| diff | claims with `INTRODUCES`, `REUSES`, `MODIFIES`, `REMOVES` |
| file content | architecture components and benchmark rows |
| commit metadata | paper, model card, config, license, benchmarks |
| blame/provenance | `section`, `quote`, `verified_by`, `verified_at` |

## Branch Rules

Use `derives_from` only when the source explicitly states model-level lineage, initialization, or direct architectural inheritance.

Examples that can justify `derives_from`:

- "We build on LLaMA-2..."
- "Initialized from..."
- "Based on the Mistral architecture..."
- "Extends the Qwen2.5 model family..."

Examples that should not justify `derives_from` alone:

- The model uses RoPE.
- The model uses GQA.
- The model has a LLaMA-like architecture.
- A third-party blog says it is similar to another model.

## Source Hierarchy

Use sources in this order:

1. **Primary paper / technical report**: architecture claims, lineage, training objective, benchmark tables.
2. **Official HuggingFace model card**: accepted when maintained by the releasing org, especially when no paper exists.
3. **Official HuggingFace config**: implementation/config values such as layer count, heads, vocab, context, MoE experts.
4. **Official GitHub repository**: implementation/config evidence and release metadata.
5. **Discovery-only sources**: search results, leaderboards, news, third-party blogs, surveys. These may point to better sources but must not back claims directly.

## Tavily Role

Tavily is a discovery engine. It may find candidate papers, official model cards, official repos, and release posts. It must not be treated as evidence by itself.

The curation flow is:

1. Tavily searches for candidate sources.
2. The source packet ranks each URL using the source hierarchy.
3. A human or curation agent approves primary/official sources.
4. Claims are extracted from those sources with exact quotes or config snippets.
5. `python scripts/validate.py`, `python scripts/validate_arxiv.py`, and tests must pass.

## Graph Views

The graph layer exposes Git-like read views:

- `branches`: model families grouped by organization and release year.
- `release_diff`: claim-level diff for a selected model.
- `shared_core`: widely adopted components that have not been removed.
- `release_summary`: one model release with parents, claims, and benchmarks.
