# Autonomous Curation Guidelines

Rules for running an LLM agent (GPT-4o, Claude, etc.) to ingest new models into KAIG.
These rules exist because the project's value is **provenance quality**, not quantity.
A single fabricated quote destroys trust. Follow every rule exactly.

---

## What an agent is allowed to do

- Use Tavily to discover candidate primary and official sources
- Fetch arxiv HTML (`ar5iv.labs.arxiv.org/html/{arxiv_id}`) and extract verbatim quotes
- Populate `section`, `quote`, `verified_at`, `verified_by` fields from that source
- Add new component entries if a genuinely new technique is described
- Add benchmark_protocol rows when a clearly cited table appears in the paper
- Set `verified_by = "ar5iv HTML"` if and only if it read the ar5iv HTML version
- Set `verified_by = "PDF direct download verified"` if and only if it downloaded and read the PDF
- Use official HuggingFace or GitHub sources for implementation/config evidence when paper evidence is absent or incomplete

## What an agent is NOT allowed to do

- **Treat Tavily as evidence.** Tavily is only source discovery; claims must be backed by the discovered source itself.
- **Invent arxiv IDs.** If you are not certain an arxiv ID exists, leave `arxiv_id = "TBD"`.
- **Paraphrase quotes.** The `quote` field must be a verbatim copy-paste from the paper, not a summary.
- **Infer derives_from without a paper citation.** If the paper does not state "we build on X" or "we initialize from X", do not add a derives_from edge.
- **Copy benchmark scores from leaderboards** (Papers With Code, Hugging Face Open LLM Leaderboard, etc.) without tracing back to the original table in the source paper.
- **Create stub models.** If the agent cannot find a real arxiv paper with a stable ID, do not create the model entry.
- **Guess component types.** Only use type values defined in schema/node_spec.md. If a new type is needed, flag it as `type: "TODO"` and open a schema question in the PR.

---

## Source hierarchy

Use sources in this order:

1. Primary paper or technical report: architecture claims, lineage, training objective, benchmark tables.
2. Official HuggingFace model card: acceptable when maintained by the releasing organization, especially when no paper exists.
3. Official HuggingFace config: accepted for implementation/config values.
4. Official GitHub repository: accepted for implementation/config values and release metadata.
5. Discovery-only sources: Tavily results, third-party blogs, surveys, news, Papers With Code, and leaderboards. These may help find primary sources but must not back claims directly.

Allowed official-source `verified_by` values for non-paper evidence:

- `official HuggingFace model card`
- `official HuggingFace config`
- `official GitHub repository`
- `official lab blog post`

Do not use model cards or GitHub repositories for benchmark scores unless the source is official and no paper table exists. Mark those benchmark rows no higher than `medium` confidence.

---

## Required output format per model

The agent must produce a JSON block matching this structure exactly:

```json
{
  "name": "ModelName-Version",
  "year": 2025,
  "org": "Organization",
  "params_total_B": 70.0,
  "params_active_B": 70.0,
  "context_length": 131072,
  "arxiv_id": "NNNN.NNNNN",
  "architecture": "dense|moe",
  "license": "Apache-2.0",
  "training_data": {
    "tokens_B": null,
    "sources": ["web"],
    "rlhf": false
  },
  "derives_from": [
    {"parent": "ParentModel", "reason": "exact phrase from paper describing lineage"}
  ],
  "benchmark_protocols": [
    {
      "benchmark": "MMLU",
      "shots": 5,
      "harness": "reported",
      "score": 72.3,
      "source": "AuthorName Year Table N (base model)",
      "provenance_confidence": "high",
      "provenance_note": "Exact table reference present in source string."
    }
  ],
  "claims": [
    {
      "uid": "modelname-component-uid-rel",
      "rel": "INTRODUCES|REUSES|MODIFIES|REMOVES",
      "component_uid": "existing-or-new-uid",
      "arxiv_id": "NNNN.NNNNN",
      "section": "§3.2",
      "quote": "Exact verbatim sentence from the paper.",
      "verified_at": "YYYY-MM-DD",
      "verified_by": "ar5iv HTML"
    }
  ]
}
```

---

## INTRODUCES vs REUSES — the single most important distinction

**INTRODUCES** means: this model is the first node in the KAIG graph to exhibit this component.
It does NOT mean "the authors invented this component."

Use INTRODUCES when:
- No existing KAIG model has a claim for this component_uid
- OR the lineage_justification explains why this is a re-introduction in a new branch

Use REUSES when:
- Any ancestor model (via derives_from chain) already has an INTRODUCES claim for this component_uid
- OR the paper explicitly says "following [Model X], we use..."

**If unsure: default to REUSES.** INTRODUCES requires explicit evidence. REUSES is the safe fallback.

---

## Quote quality rules

A quote PASSES if:
- It is a verbatim sentence or sentence fragment copied directly from the paper
- It specifically mentions the component being claimed (by name or by unambiguous description)
- It can be found by Ctrl-F in the ar5iv HTML

A quote FAILS if:
- It is a paraphrase or summary
- It is a generic statement that could apply to many components ("We follow the standard Transformer architecture")
- It comes from a figure caption alone (without corroborating body text)
- It mentions the component only tangentially

One quote per claim. If the paper uses one sentence to describe three components, you need three separate quotes — find the most specific sentence for each, or note the same sentence is shared and set `verification_confidence = "medium"`.

---

## Benchmark source rules

`provenance_confidence = "high"` requires all of:
- The source string contains "Table N", "Figure N", "§N.N", or "Appendix" pointing to a specific location
- The score matches what appears at that location
- The eval phase is labeled: "(base model)" or "(it model)"
- The shot count matches the paper's reported shots exactly

`provenance_confidence = "medium"` for:
- Blog post numbers without a table reference
- Community evaluations (HuggingFace leaderboard) without a paper citation
- Numbers where the evaluation protocol is described but the table number is not given

`provenance_confidence = "low"` for:
- Scores from secondary sources (survey papers citing another paper)
- Numbers from model cards without primary source attribution

Do NOT add a score with `provenance_confidence = "low"` unless you have exhausted other options.

---

## Validation gate

Before submitting, the agent MUST run:

```bash
python scripts/validate.py
python scripts/validate_arxiv.py
python scripts/validate_packets.py
python -m unittest discover -s tests
```

All checks must pass with zero errors. Do not submit if any fail.

---

## Per-session checklist (copy into your agent prompt)

```
You are curating a new model for KAIG. Follow AUTONOMOUS_CURATION.md exactly.

Model: {model_name}
arxiv ID: {arxiv_id}
Source to read: https://ar5iv.labs.arxiv.org/html/{arxiv_id}

Steps:
1. Fetch and read the ar5iv HTML page for this paper.
2. Identify all architectural claims (attention type, norm, PE, FFN, tokenizer, training objective).
3. For each: find the specific section and verbatim quote. Confirm the quote is present in the HTML.
4. Identify derives_from: does the paper explicitly state which prior model it builds on or initializes from?
5. Identify benchmark_protocols: find tables with MMLU/HumanEval/GSM8K. Record the table number, shot count, score. Note base vs instruct.
6. Output the JSON block exactly as specified in AUTONOMOUS_CURATION.md.
7. Do NOT add any claim where you cannot find a specific section and verbatim quote.
8. If the arxiv ID does not resolve on ar5iv, STOP and report "arxiv ID not found."

Output: a single JSON object for this model. Nothing else.
```

---

## Model tiers for agent prioritization

Run agents on these first — they have real arxiv papers and are architecturally significant:

### Tier 1 — high value, distinct architecture
- Nemotron-H (`2504.03624`) — NVIDIA hybrid Mamba/Transformer branch with open-weight releases
- Falcon-7B / Falcon-40B (`2311.16867`) — parallel attention+FFN, MQA, distinct from Falcon-180B
- Command R (`2401.09745`) — Cohere, RAG-optimized, different training objective
- OLMo-2 7B (`2501.00656`) — remaining AllenAI scale variant; 13B is already represented in KAIG
- Phi-1 / Phi-2 (`2306.11644` / `2309.05463`) — synthetic data training lineage
- Phi-3.5-MoE (`2404.14219`) — extends Phi-3 into MoE

### Tier 2 — important lineage, mostly REUSES
- Llama-3.1-Nemotron-70B-Instruct — high-scoring NVIDIA alignment branch, likely inherits Llama 3.1 architecture
- Nemotron-Mini-4B — NVIDIA pruning/distillation branch from Nemotron/Minitron lineage
- QwQ-32B — Qwen reasoning branch; verify whether it adds more than benchmark/update metadata
- LLaMA-3.1-8B/70B (`2407.21783`) — long-context RoPE extension vs LLaMA-3
- Qwen1 / Qwen1.5 (`2309.16609` / `2407.10671`) — fills Qwen family lineage gap
- DeepSeek-Coder-V2 (`2406.11931`) — code specialist with distinct MoE config

### Tier 3 — domain models (only add if paper describes architectural novelty)
- BioMistral-7B (`2402.10373`) — RLHF on medical; architecture = Mistral-7B, probably all REUSES
- Meditron-70B (`2311.16079`) — continual pretraining; likely all REUSES

Do not run agents on Tier 3 unless you have evidence of architectural novelty. Pure fine-tunes should not become core models.
