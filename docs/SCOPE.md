# KAIG Scope

## Thesis

KAIG maps Transformer evolution across model families with verifiable evidence. It shows what stayed invariant, what changed, and which design moves spread across labs.

## Core Questions

1. **Invariants:** Which components remain untouched across all major lab families? → `query.py invariant_core` — **answered**: RoPE and RMSNorm are the strict invariant-core candidates; GQA and SwiGLU are broader recurrence signals (see FINDINGS.md §1).

2. **Recurrence:** Which architectural changes recur independently across unrelated lineages? → `query.py recurrence` — **answered**: RoPE adopted by 12 independent org families; RMSNorm, GQA, and SwiGLU also recur broadly (see FINDINGS.md §3).

3. **Branching:** Which branches did different labs take to improve context length, routing, or training efficiency?
   - Context length: observable via `derives_from` reasons and `MODIFIES rope` claims. RoPE base frequency scaling is the dominant mechanism.
   - Routing (MoE): observable via `sparse-moe-ffn` claims. Expert count diverges (8 in Mixtral, 16 in DBRX, 64+ in DeepSeek-V3).
   - Training efficiency: only partially answerable — training objective and data claims exist but optimizer and hardware choices are not tracked.
   - **Space for external contribution:** if you have access to ablation data or internal lab documentation on context-length or routing design decisions, see the anonymous contribution note below.

4. **Benchmark correlation:** Which combinations of architectural choices correlate with higher MMLU within the same parameter budget? → `query.py arch_vs_bench` — **partially answered** with size-bin controls (see FINDINGS.md §4). Causal identification requires ablation studies not present in public papers.

## Semantic note: INTRODUCES vs REUSES

**INTRODUCES** in KAIG means: *first node in the KAIG graph to exhibit this component*.
It does **not** mean "the authors invented this component."

A component can be introduced in the graph by a model that adopted it from an academic paper, because KAIG models are graph nodes but technique papers are not. The `component.introduced_in` field points to the originating paper; `claim.rel = INTRODUCES` points to the first model node to adopt it.

If you see "INTRODUCES" on a claim and expect "invented", read `component.introduced_in` for the actual origin paper.

## In Scope

- Model-to-model lineage through `derives_from` (direct architectural inheritance only — not technique adoption).
- Model-to-component claims with `INTRODUCES`, `REUSES`, `MODIFIES`, `REMOVES`.
- Paper-backed evidence with section, verbatim quote, and provenance.
- Benchmark metadata when it helps compare architectural or training choices.
- Editorial reviews of technique papers (`paper.review` field) — see schema/node_spec.md.
- Graph queries that surface invariants, branching patterns, adoption spread, and persistent components.

## Evidence Only

- Technique papers, blog posts, and model cards when they justify a claim but do not create a model lineage edge.
- Withdrawn or incomplete sources when clearly labeled in provenance.
- Benchmark sources that explain scores without implying lineage.

## Out of Scope

- Closed-source model families (GPT-4, Claude, Gemini, PaLM) — no architecture paper to anchor claims.
- Speculative influence graphs with no explicit model-level adoption.
- Automatic inference of lineage from text similarity alone.
- Treating every CS paper as a graph node.
- Unverified claims without a paper section and quote.
- Pure fine-tunes or instruction-tuned variants with no architectural changes vs their base.

## Open Contribution Invitation

**Anonymous contributions are accepted.** If you have verifiable architectural knowledge (ablation data, internal lab documentation, unpublished technique papers) that answers one of the open questions in FINDINGS.md, you may contribute:

1. Open a PR following docs/CONTRIBUTING.md.
2. Use `verified_by = "ar5iv HTML"` or `"PDF direct download verified"` only if you have read the primary source. For internal/unpublished sources, propose a new `verified_by` value in the PR description and explain what it covers.
3. Omit your name from the PR if you prefer — anonymous PRs are reviewed on evidence quality, not authorship.
4. You do not need to curate a full model. A single well-evidenced claim (section + verbatim quote + benchmark row) is a valid contribution.

## Suggested UI Story

- **Model diff view:** side-by-side comparison of two models showing INTRODUCES/REMOVES/MODIFIES with tooltips containing verbatim quotes.
- **Lineage view:** directed graph from Transformer to present; edge labels show the architectural reason for each derives_from.
- **Invariant core view:** highlight RoPE/RMSNorm/SwiGLU/GQA as the convergent core; show which models adopted each and when.
- **Component diffusion view:** timeline of when each technique spread across org families.
- **Paper review panel:** for technique papers with `review` field, show core_claim, limitation, and ecosystem_impact inline.

## Release Rule

If a new paper or node type does not answer one of the four core questions above, it should stay out of the main graph until it proves value.
