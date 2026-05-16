# KAIG Empirical Findings

Findings derived from `seed/seed.json` as of 2026-05-16 (86 models, 337 claims, 45 components, 34 organizations). All numbers reproduce by running the listed query commands against the same seed file.

Reproduce:

```bash
.venv/bin/python scripts/query.py recurrence
.venv/bin/python scripts/query.py invariant_core
.venv/bin/python scripts/query.py arch_vs_bench
.venv/bin/python scripts/query.py persistent
```

---

## Finding 1: The strict invariant core is RoPE + RMSNorm

```
python scripts/query.py invariant_core
```

`invariant_core` returns never-removed components adopted by at least 3 organizations. Two components clear the stricter 8+ organization bar Atlas uses for "convergent core" reporting:

| Component | Independent orgs | Models | First seen |
|---|---:|---:|---:|
| RoPE (Rotary PE) | 15 | 37 | 2022 (GPT-NeoX-20B) |
| RMSNorm | 13 | 28 | 2023 |

**Interpretation:** RoPE and RMSNorm are the only components in the verified KAIG slice that satisfy both filters: adopted by 8+ independent organizations and never removed in any verified release.

Broader recurrence analysis (8+ org threshold without the "never removed" filter):

```
python scripts/query.py recurrence
```

| Component | Independent orgs | Status |
|---|---:|---|
| Decoder-Only Architecture | 19 | Strict invariant + broad recurrence |
| RoPE (Rotary PE) | 15 | Strict invariant + broad recurrence |
| RMSNorm | 13 | Strict invariant + broad recurrence |
| GQA (Grouped-Query Attention) | 12 | Broad recurrence, modifies MHA |
| SwiGLU FFN | 12 | Broad recurrence, replaces GELU/ReLU FFN |
| SentencePiece BPE | 9 | Broad recurrence, contested by tiktoken post-2024 |

**What this implies:** The open LLM ecosystem converged hard around decoder-only + RoPE + RMSNorm + GQA + SwiGLU. Only the first three satisfy the stricter "never removed" bar; GQA and SwiGLU are modifications/replacements of earlier components, which is why they fall out of the strict filter even though their organizational reach is comparable.

**Caveat:** Still a small public-evidence sample. Treat as a strong recurrence/convergence signal, not as a universal law of model design.

---

## Finding 2: Pre-2023 components did not converge — they diverged

Components introduced before 2023 show the opposite pattern: adopted in some lineages, actively rejected in others.

```
python scripts/query.py recurrence
```

| Component | Contested? | Removed/modified by |
|---|---|---|
| Learned absolute PE | Removed | BLOOM, GPT-NeoX, LLaMA-1 all dropped it |
| ReLU FFN | Removed | LLaMA-1 replaced with SwiGLU |
| Multi-head attention (MHA) | Modified | LLaMA-2 to GQA, Falcon to MQA, DeepSeek-V2 to MLA |
| Post-layer norm | Removed | GPT-2 replaced with pre-LN |
| Pre-layer norm | Contested | Introduced by GPT-2, not adopted uniformly by BLOOM / GPT-NeoX |
| GELU FFN | Removed in modern lineages | Survives only in 4 orgs (BigScience, EleutherAI, OpenAI, TII) |

**Interpretation:** Decisive selection event between 2022 and 2023. Pre-LLaMA-1: active experimentation, components frequently removed. Post-LLaMA-1: choices solidified fast. The LLaMA-1 / LLaMA-2 release sequence acted as a coordination mechanism — not because Meta's choices were technically superior in every case, but because the open-source ecosystem anchored on them.

---

## Finding 3: Cross-lineage convergence is independent of organizational proximity

```
python scripts/query.py recurrence
```

RoPE is the single most universally adopted component in the verified graph: 15 independent organizations adopted it despite:

- Being proposed in a standalone academic paper (RoFormer, Su et al. 2021) before any major LLM used it.
- First applied in an open model (GPT-NeoX-20B) that was not widely influential.
- Competing alternatives existing simultaneously (ALiBi used by BLOOM-176B / Jais / Baichuan2; absolute PE used by GPT-3).

The pattern — proposed in academia, first model adoption, rapid cross-org convergence — repeats for RMSNorm (13 orgs), SwiGLU (12 orgs), and GQA (12 orgs). All four were published as technique papers (RoFormer, Zhang & Sennrich 2019, Shazeer 2020, Ainslie et al. 2023) before broad model adoption. Treat as a recurrence signal, not proof of causal superiority.

---

## Finding 4: Size-controlled component-MMLU correlation (with honest caveats)

```
python scripts/query.py arch_vs_bench
```

Within the medium-size bin (20–100B active parameters), components associated with higher MMLU:

| Component | n models | avg MMLU | range |
|---|---:|---:|---|
| RL Reasoning Objective (GRPO) | 2 | 89.8 | 87.8–90.8 |
| MLA attention | 3 | 85.9 | 78.5–90.8 |
| Sparse MoE FFN | 5 | 84.1 | 77.3–90.8 |
| tiktoken BPE | 8 | 82.1 | 71.3–90.8 |
| RMSNorm | 11 | 78.6 | 63.4–90.8 |
| SwiGLU FFN | 10 | 77.8 | 63.4–88.5 |
| GQA | 9 | 77.8 | 68.9–87.8 |

**Critical caveat — do not overinterpret:** This is a correlation-over-time analysis within a single size bin. GRPO, MLA, and MoE score higher partly because they are post-2024 components adopted in models that were also trained on more data and with better recipes. We cannot separate architectural contribution from training-quality contribution with this data. Treat this table as a list of *hypotheses to test*, not conclusions.

**What you would need for a causal claim:** ablation studies holding training data, tokens, and optimizer fixed while varying architecture. We do not have that. No public dataset does. The honest use of Finding 4 is: "models adopting these components score higher, which motivates further controlled study."

---

## Open questions (contributions welcome)

These questions are answerable with the KAIG data model but require more claims data than currently exists:

1. **Context length targeting:** Which architectural changes were explicitly motivated by extending context length, and do they cluster by lab or by year? (Requires labeling claims by optimization target — not currently in the schema.)
2. **Routing efficiency:** Among MoE models, does expert count (8 vs 16) or top-k routing (2 vs 4) predict MMLU within the same active-parameter budget? (Requires more MoE models with benchmarks.)
3. **Tokenizer and MMLU:** Is the tiktoken/MMLU correlation driven by tokenizer quality or by the fact that tiktoken-adopting models are all post-2024? A controlled comparison using models that switched tokenizers (LLaMA-2 to LLaMA-3) would be the right test.

If you can answer one of these with verifiable evidence, open a PR following [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md). Anonymous contributions accepted.
