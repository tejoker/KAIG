# KAIG Atlas API

KAIG Atlas is a local backend for evidence-backed model architecture reports.
It uses Python stdlib HTTP serving and reads the local `seed/seed.json` plus
`research_packets/*.sources.json`.

Start the server:

```bash
python scripts/atlas.py serve --host 127.0.0.1 --port 8765
```

## Response Shape

All report endpoints return:

```json
{
  "report_id": "component-timeline",
  "title": "Component Timeline: Rotary Positional Embedding (RoPE)",
  "answer": "Human-readable summary.",
  "evidence": [],
  "caveats": [],
  "next_actions": [],
  "supporting_queries": []
}
```

Schema: `schema/atlas_report.schema.json`.

The important frontend rule: show `caveats` near the answer, not hidden in a
footer. KAIG's value is trust, not just retrieval.

## Endpoints

### `GET /health`

Returns service status.

### `GET /questions`

Returns prepared demo questions.

### `GET /demo`

Returns the full Hacknation demo bundle in order: convergent core, RoPE
timeline, LLaMA-2 to LLaMA-3 diff, DeepSeek-V3 novelty, benchmark risk, and
source discovery queue.

### `GET /openapi.json`

Returns a lightweight OpenAPI schema for the local Atlas API.

### `GET /ask`

Natural-language router over report builders.

Query params:

- `question`: required
- `model`: optional model focus
- `component`: optional component UID
- `packet`: optional source packet slug
- `include_low_confidence`: optional boolean

Example:

```bash
curl "http://127.0.0.1:8765/ask?question=what%20is%20the%20convergent%20core"
```

### `POST /ask`

JSON version of `GET /ask`.

```json
{
  "question": "is DeepSeek-V3 architecturally novel?",
  "model": "DeepSeek-V3"
}
```

### `GET /core`

Reports convergent-core candidates.

Query params:

- `min_orgs`: default `8`
- `include_low_confidence`: optional boolean

### `GET /models`

Reports model catalog metadata.

Query params:

- `claimed_only`: optional boolean, filters to models with claim-backed rows
- `limit`: optional integer

### `GET /components`

Reports component catalog metadata with adoption counts.

Query params:

- `type`: optional component type filter, e.g. `attention`
- `limit`: optional integer
- `include_low_confidence`: optional boolean

### `GET /evidence`

Reports quote-backed claims, optionally filtered by model and component.

Query params:

- `model`: optional model name, e.g. `LLaMA-3`
- `component`: optional component UID, e.g. `rope`
- `limit`: optional integer, default `20`
- `include_low_confidence`: optional boolean

### `GET /diff`

Reports one model's release diff.

Query params:

- `model`: default `LLaMA-3`

### `GET /novelty`

Reports the transparent architecture novelty heuristic for one model.

Query params:

- `model`: default `DeepSeek-V3`

### `GET /component`

Reports component adoption timeline.

Query params:

- `uid`: default `rope`

### `GET /timeline`

Alias for component timeline.

Query params:

- `component`: default `rope`

### `GET /compare`

Reports pairwise claim comparison between two model releases.

Query params:

- `base`: default `LLaMA-2`
- `target`: default `LLaMA-3`

### `GET /benchmark-risk`

Reports benchmark rows and benchmark families that need protocol care before
comparison.

Query params:

- `model`: optional model focus

### `GET /sources`

Reports Tavily source packet summaries.

Query params:

- `packet`: optional packet slug, e.g. `deepseek-coder-v2`

Important: source packets are discovery leads only. They are not evidence until
a curator directly reads primary or official sources and extracts exact quotes.
Each packet summary includes `curation_readiness`, a heuristic score and next
step based on whether primary or official fallback sources were discovered.

### `GET /curation-prompt`

Builds a strict curation-agent prompt from one source packet.

Query params:

- `packet`: packet slug, e.g. `deepseek-coder-v2`

The prompt is an instruction scaffold only. It is not evidence and should not be
used to edit `seed/seed.json` unless source reading and validation are allowed.

## CLI Equivalents

```bash
python scripts/atlas.py core
python scripts/atlas.py models --claimed-only --limit 10
python scripts/atlas.py components --type attention --limit 10
python scripts/atlas.py evidence --model LLaMA-3 --component rope
python scripts/atlas.py demo
python scripts/atlas.py diff --model LLaMA-3
python scripts/atlas.py novelty --model DeepSeek-V3
python scripts/atlas.py component rope
python scripts/atlas.py compare --base LLaMA-2 --target LLaMA-3
python scripts/atlas.py benchmark-risk
python scripts/atlas.py sources --packet deepseek-coder-v2
python scripts/atlas.py curation-prompt --packet deepseek-coder-v2
python scripts/atlas.py openapi
```
