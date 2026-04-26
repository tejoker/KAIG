# Hacknation Backend Brief

## Positioning

KAIG Atlas is a provenance-backed backend for tracing how LLM architecture ideas
spread across labs.

The one-line pitch:

> Git blame for AI architecture: ask where a model idea came from, who reused it,
> what changed, and which paper quote proves it.

This should land with research-heavy judges because the backend is not another
chat wrapper. It is evidence infrastructure: graph lineage, source quotes,
benchmark protocol warnings, and transparent novelty heuristics.

## Backend MVP

The backend entry point is `scripts/atlas.py`.

It exposes:

- `ask`: natural-language routing to evidence-backed reports.
- `core`: convergent-core report.
- `diff`: release-level model diff.
- `novelty`: transparent architecture novelty heuristic.
- `component`: component adoption timeline.
- `compare`: pairwise model claim comparison.
- `benchmark-risk`: benchmark protocol warning report.
- `serve`: a dependency-free HTTP API using Python stdlib.
- `/questions`: prepared demo questions.
- `/ask`: report generation for a question and optional model.
- `/health`: simple service check.

Example:

```bash
python scripts/atlas.py ask "what is the convergent core?"
python scripts/atlas.py ask "is DeepSeek-V3 architecturally novel?" --model DeepSeek-V3
python scripts/atlas.py component rope
python scripts/atlas.py compare --base LLaMA-2 --target LLaMA-3
python scripts/atlas.py serve --host 127.0.0.1 --port 8765
```

## Demo Flow

1. Open with the problem: AI labs publish model papers, but there is no good
   backend for tracking architectural inheritance with exact evidence.
2. Ask: "what is the convergent core?"
3. Show that the answer includes component adoption counts and exact source
   quotes, not just a generated paragraph.
4. Ask: "is DeepSeek-V3 architecturally novel?"
5. Show the novelty heuristic and the claims that drive the score.
6. Ask for the RoPE timeline and show year-by-year adoption across orgs.
7. Compare `LLaMA-2` to `LLaMA-3` and show exact changed components.
8. Ask: "which benchmark protocols are risky?"
9. Explain that serious research tools must warn before comparing mixed evals.

## Judge Hooks

- For MIT: this is a reproducible research graph with explicit provenance.
- For OpenAI: this is architecture intelligence and eval hygiene, not UX gloss.
- For hackathon judges: it is demoable through one API call and has clear
  expansion paths.

## Be Careful Saying

Use:

- "KAIG shows evidence for convergence in the verified public graph."
- "This is a transparent heuristic, not a causal novelty metric."
- "Benchmark protocol risk means comparison needs care, not that the score is wrong."

Avoid:

- "This proves the component caused higher MMLU."
- "This model copied another model" unless a source explicitly says lineage.
- "Closed-source models are included" because KAIG excludes them without public evidence.

## Next Backend Upgrades

- Add a real retrieval layer over quotes so users can ask follow-up questions.
- Add signed source packets for curation review.
- Add an optional OpenAI-powered planner that only calls safe KAIG tools and
  always returns cited evidence.
