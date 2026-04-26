# Adding a Model to KAIG

Every edge must be traceable to a paper section. No section = not mergeable.

## The fast path: contribute ONE claim (Claim PR)

If you don’t want to understand the whole dataset, don’t. KAIG accepts **one verified claim at a time**.

Flow:

```text
Model -> Component UID -> Relation -> Source (arXiv ID) -> Section -> Quote -> Submit PR
```

### How to submit a Claim PR

1. Run Atlas:

```bash
make atlas-serve
make frontend-dev
```

2. Open `http://127.0.0.1:5173` and go to **Contribute**.
3. Fill the form and click **Generate claim file preview**.
4. Copy the JSON from the preview response and add it as a new file under:

```text
contrib/claims/<suggested>.json
```

5. Run validations locally:

```bash
python scripts/validate_claims.py
python scripts/validate.py
```

CI will reject the PR if the claim references an unknown model/component/paper, uses a non-allowed `verified_by`, or misses `section`/`quote`.

## Checklist

- [ ] Paper exists on arxiv with a stable ID
- [ ] Every claim has `section` (e.g. `§3.2`) and `quote` (verbatim sentence)
- [ ] Every claim has `verified_at` (`YYYY-MM-DD`) and `verified_by` provenance
- [ ] `verified_by` uses an allowed value from the strict taxonomy (see below)
- [ ] `derives_from` lists direct parent(s) only — not transitive ancestors
- [ ] All referenced `component_uid` values exist in `components` array (add new ones if needed)
- [ ] `TBD` fields are only acceptable for models with no full technical report yet

## Step 1 — Add the paper

```json
{
  "arxiv_id": "XXXX.XXXXX",
  "title": "Full paper title",
  "year": 2025,
  "authors": ["Last1 et al."],
  "url": "https://arxiv.org/abs/XXXX.XXXXX"
}
```

## Step 2 — Add new components (if any)

Only add a component if it is genuinely new. Check existing `components` array first.

```json
{
  "uid": "my-new-component",       // kebab-case slug, globally unique
  "name": "Human-readable Name",
    "type": "attention|norm|pe|tokenizer|ffn|training_obj|optimizer|data|arch|ssm",
  "description": "One sentence: what it does technically.",
  "introduced_in": "XXXX.XXXXX"   // arxiv_id of the paper that first proposed it
}
```

## Step 3 — Add the model

```json
{
  "name": "ModelName-Version",
  "year": 2025,
  "org": "Organization",
  "params_total_B": 70.0,
  "params_active_B": 70.0,        // same as params_total_B if dense
  "context_length": 131072,
  "arxiv_id": "XXXX.XXXXX",
  "architecture": "dense|moe",
  "license": "Apache-2.0",
  "training_data": {"tokens_B": null, "sources": ["web"], "rlhf": false},
  "derives_from": [{"parent": "ParentModel", "reason": "Direct architectural reason"}],
  "benchmark_protocols": [],
  "claims": []
}
```

## Step 4 — Write claims

One claim per architectural decision. Use `rel` to classify:

| `rel` | When to use |
|-------|-------------|
| `INTRODUCES` | First use of this component in this lineage |
| `REUSES` | Explicitly adopts unchanged from prior work |
| `MODIFIES` | Same component, different hyperparams or behavior |
| `REMOVES` | Explicitly replaces or drops a prior component |

```json
{
  "uid": "modelname-component-uid-rel",   // must be globally unique
  "rel": "INTRODUCES",
  "component_uid": "my-new-component",
  "arxiv_id": "XXXX.XXXXX",
  "section": "§3.2",                      // required
  "table": "Table 3",                     // optional
  "quote": "Exact sentence from the paper.", // required, verbatim
  "verified_at": "2026-04-23",            // required, YYYY-MM-DD
  "verified_by": "ar5iv HTML",            // required provenance source
  "lineage_justification": "Re-introduced in this branch with model-specific implementation details." // required only for re-introduction in lineage
}
```

Allowed `verified_by` values:

- `ar5iv HTML`
- `PDF direct download verified`
- `Meta blog — arxiv paper withdrawn`
- `arxiv abstract — paper withdrawn`
- `huggingface.co/tiiuae/falcon-180B model card`
- `huggingface.co/mistralai/Mixtral-8x22B model card`
- `databricks.com blog post verified`
- `official HuggingFace model card`
- `official HuggingFace config`
- `official GitHub repository`
- `official lab blog post`

Confidence tiers used by query defaults:

- `high`: `ar5iv HTML`, `PDF direct download verified`
- `medium`: `huggingface.co/tiiuae/falcon-180B model card`, `huggingface.co/mistralai/Mixtral-8x22B model card`, `databricks.com blog post verified`, `official HuggingFace model card`, `official HuggingFace config`, `official GitHub repository`, `official lab blog post`
- `low`: `Meta blog — arxiv paper withdrawn`, `arxiv abstract — paper withdrawn`

Low-confidence claims are excluded by default in claim-driven query outputs unless `--include-low-confidence` is set.

## Step 5 — Add benchmark_protocols

One entry per benchmark run. `shots`, `harness`, `source`, and `score` all required.

```json
"benchmark_protocols": [
  {
    "benchmark": "MMLU",
    "shots": 5,
    "harness": "reported",
    "source": "AuthorName Year Table N (base model)",
    "score": 72.3,
    "provenance_confidence": "high",
    "provenance_note": "Exact table reference present in source string."
  }
]
```

Allowed harness values: `reported` | `lm-eval` | `internal`

Benchmark normalization requirements (mandatory for honest cross-paper use):

- Keep benchmark names canonical and consistent (`MMLU`, `MMLU-Pro`, `HumanEval`, etc.).
- Keep exact shot count from source table; do not copy defaults from other models.
- `source` must point to exact origin (`Author Year Table N` or equivalent section/table citation).
- Add phase marker to `source` when known: `(Base model)` or `(IT model)`.
- Never compare or average rows across different harness values.
- Never mix CoT and non-CoT rows for a single claimed comparison.
- If paper evaluation pipeline differs from common practice, document it in PR notes and avoid headline comparisons.

## Step 6 — Add derives_from with reason

```json
"derives_from": [
  {"parent": "LLaMA-2", "reason": "GQA, SwiGLU, RMSNorm baseline"},
  {"parent": "LLaMA-3", "reason": "RoPE base frequency 1M for long context"}
]
```

## Verification

```bash
python3 scripts/validate.py           # schema + semantic checks
python3 scripts/validate_arxiv.py     # arxiv ID format checks
python3 scripts/validate_packets.py   # Tavily packet structure checks
python3 scripts/query.py diff --model YourModel
python3 scripts/query.py benchmark --model YourModel
```
