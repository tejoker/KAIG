# KAIG Atlas Demo Script

## Primary Demo: Open Evidence Graph For LLM Architecture

Positioning:

"KAIG is Git blame for open LLM architecture. Every model release is a commit, every architecture change is a diff, and every claim links to exact source evidence."

Run:

```bash
make atlas-serve
make frontend-dev
```

Open `http://127.0.0.1:5173`.

### 60-Second Flow

1. Use **Ask**: "What changed from LLaMA-2 to LLaMA-3?"
2. Show the **model release as commit** view: parent, files changed, evidence, source links.
3. Use **Explore** to show the lineage tree and RoPE timeline.
4. Use **Contribute** to show the Claim PR flow: Model -> Component -> Relation -> Source -> Section -> Quote.
5. Use **Review queue** to show trust badges and benchmark caveats.

Judge language:

"We automate the search, not the truth. Discovery packets are leads; claims only enter KAIG with source, section, quote, schema validation, and tests."

## Legacy Hacknation Atlas Demo

## Setup

Fastest safe path:

```bash
python scripts/atlas.py demo
make frontend-dev
```

The frontend includes a bundled offline demo snapshot. If the Python backend is
not running, the judge flow still opens and clearly labels itself as offline demo
mode.

Run the backend:

```bash
python scripts/atlas.py serve --host 127.0.0.1 --port 8765
```

Optional CLI-only path:

```bash
python scripts/atlas.py core
python scripts/atlas.py component rope
python scripts/atlas.py compare --base LLaMA-2 --target LLaMA-3
python scripts/atlas.py novelty --model DeepSeek-V3
python scripts/atlas.py benchmark-risk
python scripts/atlas.py sources
python scripts/atlas.py models --claimed-only --limit 10
python scripts/atlas.py components --type attention --limit 10
python scripts/atlas.py evidence --model LLaMA-3 --component rope
python scripts/atlas.py demo
```

## Demo Story

For a one-call backend proof, run:

```bash
python scripts/atlas.py demo
```

Then use the individual commands below when presenting interactively.

### 1. Open With The Problem

"AI model papers are scattered across arXiv, HuggingFace, GitHub, and blogs.
There is no trustworthy backend for asking where an architectural idea came
from, who reused it, and what exact source proves the claim."

### 2. Show Convergent Core

Command:

```bash
python scripts/atlas.py core
```

Point out:

- adoption counts across independent orgs
- exact sample quote
- caveat that this is graph evidence, not causal proof

### 3. Show RoPE Timeline

Command:

```bash
python scripts/atlas.py component rope
```

Point out:

- first verified model adoption
- year-by-year spread
- organizations covered
- no removals in the verified slice

### 4. Show Model Diff

Command:

```bash
python scripts/atlas.py compare --base LLaMA-2 --target LLaMA-3
```

Point out:

- tiktoken BPE added
- RoPE modified
- SentencePiece removed
- every changed component has quote-backed evidence

### 5. Show Novelty Heuristic

Command:

```bash
python scripts/atlas.py novelty --model DeepSeek-V3
```

Point out:

- transparent scoring
- claim counts are visible
- no claim that the heuristic is peer-reviewed

### 6. Show Benchmark Risk

Command:

```bash
python scripts/atlas.py benchmark-risk
```

Point out:

- KAIG warns before comparing mixed benchmark protocols
- this is research hygiene that most leaderboard demos skip

### 7. Show Source Discovery Queue

Command:

```bash
python scripts/atlas.py sources
```

Point out:

- Tavily is used only for discovery
- packets rank primary/official sources
- snippets are never treated as evidence

### 8. Show UX-Ready Catalogs

Command:

```bash
python scripts/atlas.py models --claimed-only --limit 10
python scripts/atlas.py components --type attention --limit 10
```

Point out:

- the frontend can discover valid models/components from the backend
- claim-backed filters prevent demoing empty stub models by accident

### 9. Show Direct Evidence Lookup

Command:

```bash
python scripts/atlas.py evidence --model LLaMA-3 --component rope
```

Point out:

- the backend can jump straight to quote-backed proof
- every claim includes section, provenance, and confidence

## Best Closing Line

"KAIG Atlas is not another chatbot over papers. It is an evidence backend for AI
architecture history: graph lineage, exact quotes, benchmark caveats, and
curation workflows in one API."
