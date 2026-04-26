# KAIG Atlas Architecture

## Community Evidence Extension

The repo now prioritizes a community contribution path for source-backed LLM
architecture claims.

```mermaid
flowchart LR
    Source["Primary / official source"] --> Claim["Claim PR draft"]
    Claim --> Contract["Evidence contract"]
    Contract --> Validators["Schema + tests"]
    Validators --> Graph["KAIG seed graph"]
    Graph --> UI["Ask / Explore / Contribute"]
```

Design rules:

- A claim enters the graph only with model, component, relation, source, section, and quote.
- Discovery packets are leads only; they cannot write claims directly.
- Model pages present releases as commits with parent, files changed, benchmark caveats, and evidence.
- Trust badges distinguish verified claims, needs-review work, source-discovery leads, benchmark risk, and low confidence.
- The frontend has an offline fallback snapshot so the KAIG demo never dies.

KAIG Atlas is intentionally small: it is a backend/report layer over the
existing KAIG data model. It does not mutate `seed/seed.json`.

## Data Flow

```mermaid
flowchart LR
    Seed["seed/seed.json"] --> Atlas["scripts/atlas.py"]
    Packets["research_packets/*.sources.json"] --> Atlas
    Atlas --> CLI["CLI reports"]
    Atlas --> HTTP["HTTP endpoints"]
    Atlas --> Tests["Regression tests"]
```

## Layers

### Source Of Truth

- `seed/seed.json`: model metadata, components, claims, benchmarks.
- `research_packets/*.sources.json`: Tavily discovery leads.

Source packets are not evidence. They only help curators find primary or
official sources.

### Report Builders

`scripts/atlas.py` exposes pure report-builder functions:

- `convergent_core_report`
- `component_timeline_report`
- `pairwise_diff_report`
- `novelty_report`
- `benchmark_risk_report`
- `source_discovery_report`
- `model_catalog_report`
- `component_catalog_report`
- `evidence_report`
- `demo_bundle`

These functions return JSON-serializable dictionaries with a common report
shape: `report_id`, `title`, `answer`, `evidence`, `caveats`, `next_actions`,
and `supporting_queries`.

### Interfaces

The same report builders power:

- CLI commands, e.g. `python scripts/atlas.py component rope`
- HTTP endpoints, e.g. `GET /component?uid=rope`
- tests in `tests/test_real_data.py`

This keeps demo behavior and automated tests aligned.

## Trust Rules

- Prefer verified claims by default.
- Exclude low-confidence claims unless explicitly requested.
- Keep caveats next to report answers.
- Do not infer model lineage from similarity alone.
- Do not treat Tavily snippets as evidence.

## Extension Points

Safe additions:

- new report builders that read local data only
- new CLI commands wired to those report builders
- new HTTP endpoints that call existing report builders
- tests that assert report IDs, key evidence, and caveats

Risky additions:

- automatic edits to `seed/seed.json`
- new dependencies before demo day
- claims not backed by section plus verbatim quote
- benchmark comparisons across mixed protocols without warnings
