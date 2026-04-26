# KAIG Empirical Findings

Findings derived from seed.json as of 2026-04-25. All numbers reproducible via `python scripts/query.py`.

---

## Finding 1: The strict invariant core is RoPE + RMSNorm

```
python scripts/query.py invariant_core
```

`invariant_core` returns never-removed components adopted by at least 3 organizations. Applying the stricter 8+ organization threshold used by Atlas yields two invariant-core candidates: adopted by at least 8 independent organizations and not removed in the verified KAIG slice.

| Component | Orgs | Models | First appeared |
|---|---|---|---|
| RoPE (Rotary PE) | 12 | 21 | 2022 (GPT-NeoX-20B) |
| RMSNorm | 10 | 21 | 2023 |

**Interpretation:** RoPE and RMSNorm are the strongest strict invariant-core candidates under the current verification filters.

Broader recurrence analysis still shows a four-component post-2023 convergence pattern:

```
python scripts/query.py recurrence
```

| Component | Independent orgs | Interpretation |
|---|---:|---|
| RoPE (Rotary PE) | 12 | Strict invariant + broad recurrence |
| RMSNorm | 10 | Strict invariant + broad recurrence |
| GQA (Grouped-Query Attention) | 8 | Broad recurrence, but not strict invariant |
| SwiGLU FFN | 8 | Broad recurrence, but not strict invariant |

**What this implies:** The open LLM ecosystem converged strongly around RoPE, RMSNorm, GQA, and SwiGLU, but only RoPE and RMSNorm currently satisfy the stricter "8+ orgs and never removed" invariant-core rule.

**Caveat:** This is still a small public-evidence sample. Treat the four-component pattern as a strong recurrence/convergence signal, not as a universal law of model design.

---

## Finding 2: Pre-2023 components did not converge — they diverged

Components introduced before 2023 show the opposite pattern: they were adopted in some lineages and actively rejected in others.

```
python scripts/query.py recurrence
```

| Component | Contested? | Removed/modified by |
|---|---|---|
| Learned absolute PE | Removed by 3 models | BLOOM, GPT-NeoX, LLaMA-1 all dropped it |
| ReLU FFN | Removed | LLaMA-1 replaced with SwiGLU |
| Multi-head attention (MHA) | Modified | LLaMA-2 → GQA, Falcon → MQA, DeepSeek-V2 → MLA |
| Post-layer norm | Removed | GPT-2 replaced with pre-LN |
| Pre-layer norm | Contested | Introduced by GPT-2, never adopted by BLOOM/GPT-NeoX in same way |

**Interpretation:** The ecosystem underwent a decisive selection event between 2022 and 2023. Before LLaMA-1: active architectural experimentation, components frequently removed. After LLaMA-1: architectural choices rapidly solidified. The LLaMA-1/LLaMA-2 release sequence appears to have acted as a coordination mechanism — not because Meta's choices were technically superior in all cases, but because the open-source ecosystem anchored on them.

---

## Finding 3: Cross-lineage convergence is independent of organizational proximity

```
python scripts/query.py recurrence
```

RoPE is the single most universally adopted component in the verified graph: 12 independent organizations adopted it despite:
- Being proposed in a standalone academic paper (RoFormer, Su et al. 2021) before any major LLM used it
- Being first applied in an open model (GPT-NeoX-20B) that was not widely influential
- Competing alternatives existing simultaneously (ALiBi used by BLOOM-176B, absolute PE used by GPT-3)

The pattern — proposed in academia → first model adoption → rapid cross-org convergence — repeats for RMSNorm, SwiGLU, and GQA. All four were published as technique papers (RoFormer, Zhang & Sennrich 2019, Noam Shazeer 2020, Ainslie et al. 2023) before broad model adoption. Treat this as a recurrence signal rather than proof of causal superiority.

---

## Finding 4: Size-controlled component-MMLU correlation (with honest caveats)

```
python scripts/query.py arch_vs_bench
```

Within the medium-size bin (20–100B active parameters), components associated with higher MMLU:

| Component | n models | avg MMLU | range |
|---|---|---|---|
| MLA attention | 3 | 85.9 | 78.5–90.8 |
| Sparse MoE FFN | 5 | 84.1 | 77.3–90.8 |
| tiktoken BPE | 8 | 82.1 | 71.3–90.8 |
| RMSNorm | 11 | 78.6 | 63.4–90.8 |
| GQA | 9 | 77.8 | 68.9–87.8 |

**Critical caveat — do not overinterpret:** This is still a correlation-over-time analysis within a single size bin. MLA and MoE score higher partly because they are post-2024 components adopted in models that were also trained on more data and with better recipes. We cannot separate architectural contribution from training quality contribution with this data. This table is useful for identifying *hypotheses to test*, not conclusions.

**What you would need for a causal claim:** ablation studies holding training data, tokens, and optimizer fixed while varying architecture. We don't have that. No public dataset does. The honest use of Finding 4 is: "models adopting these components score higher, which motivates further controlled study."

---

## Open questions (contributions welcome)

These questions are answerable with the KAIG data model but require more claims data than currently exists:

1. **Context length targeting:** Which architectural changes were explicitly motivated by extending context length, and do they cluster by lab or by year? (Requires labeling claims by optimization target — not currently in the schema.)

2. **Routing efficiency:** Among MoE models, does expert count (8 vs 16) or top-k routing (2 vs 4) predict MMLU within the same active-parameter budget? (Requires more MoE models with benchmarks.)

3. **Tokenizer and MMLU:** Is the tiktoken–MMLU correlation driven by tokenizer quality or by the fact that tiktoken-adopting models are all post-2024? A controlled comparison using models that switched tokenizers (LLaMA-2→LLaMA-3) would be the right test.

**If you can answer one of these with verifiable evidence, open a PR following docs/CONTRIBUTING.md. Anonymous contributions accepted — see docs/CONTRIBUTING.md for the no-attribution option.**
