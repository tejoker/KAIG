# Suspicious / mis-cited stub models

This document tracks stub models in `seed/seed.json` whose `arxiv_id` does
**not** point at a paper about the model. The arxiv IDs pass format
validation (`scripts/validate_arxiv.py`) but the underlying paper is a
different work in an unrelated field (physics, mathematics, network theory,
medical imaging, etc.).

A future PR should either:
1. **Replace** the arxiv ID with the model's real release source (paper, blog,
   or HuggingFace model card) and re-run the extraction pipeline, or
2. **Delete** the stub if no primary source exists.

## Wrong arxiv ID (paper is about something else entirely)

These stubs cite an arxiv ID whose paper title has no relationship to the
named model. Most likely cause: an earlier seeding pass hallucinated plausible
arxiv IDs without verification.

| Stub model | Cited arxiv | Actual paper subject |
|---|---|---|
| Qwen1.5-7B / 14B / 72B | 2410.03571 | "Generative AI in the Software Engineering Domain: Tensions of Occupational Identity…" |
| Dbrx-Instruct | 2405.01305 | "Distributed Representations Enable Robust Multi-Timescale Computation in Neuromorphic Hardware" |
| Command-R / Command-R-Plus | 2402.08102 | "Routing entanglement through quantum networks" |
| Arctic | 2402.15123 | "Turbulent Accelerating Combusting Flows with a Methane-Vitiated Air Flamelet Model" |
| OpenLLaMA-7B-v2 | 2309.00614 | "Baseline Defenses for Adversarial Attacks Against Aligned Language Models" |
| Aya-23-8B | 2405.13655 | "A Deep Learning Approach to Multi-Fiber Parameter Estimation… in Diffusion MRI" |
| Alpaca-7B | 2303.13496 | "The effectiveness of MAE pre-pretraining for billion-scale pretraining" |
| Vicuna-13B-v1.5 | 2306.05685 | "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena" (Vicuna is evaluated but not its release paper) |
| Indic-LLM-13B | 2404.11816 | "Tailoring Generative Adversarial Networks for Smooth Airfoil Design" |
| AFRILM-13B | 2305.13735 | "Aligning Large Language Models through Synthetic Feedback" |
| CodeQwen1.5-7B | 2407.10304 | "Systematic analysis of the effectiveness of adding human mobility data to covid-19…" |
| Mathstral-7B | 2405.17888 | "Getting More Juice Out of the SFT Data: Reward Learning from Human Demonstration…" |
| LegalLlama-13B | 2402.03872 | "Upper deviation probabilities for level sets of a supercritical branching random walk" |
| KoLlama-13B | 2403.01956 | "Hybrid Active-Passive RIS Transmitter Enabled Energy-Efficient Multi-User Communication…" |
| HyperCLOVA-X-22B | 2404.10462 | "Pulse Engineering via Projection of Response Functions" |
| OpenCALM-7B | 2309.11363 | "Robert's theorem and graphs on complete lattices" |
| Swallow-13B | 2405.15189 | "Soap: Enhancing Efficiency of Generated Code via Self-Optimization" |
| ruGPT-3.5-13B | 2310.08272 | "From QFT to Boltzmann: Freeze-in in the presence of oscillating mass" |
| YaLM-100B | 2303.09660 | "Explainable GeoAI: Can saliency maps help interpret…" |
| Tucano-13B | 2406.08215 | "SumHiS: Extractive Summarization Exploiting Hidden Structure" |
| SeaLLM-7B | 2401.10960 | "Non-local origin and correlations in the Johnson noise at nonuniform temperatures" |
| Mistral-Saba-24B | 2502.12147 | "Learning Smooth and Expressive Interatomic Potentials for Physical Property Prediction" |
| LLaVA-NeXT-34B | 2401.00368 | "Improving Text Embeddings with Large Language Models" |
| FinGPT-13B | 2306.06031 | (paper exists but covers a benchmark/framework, not the 13B release) — re-verify |

## Mistral family confusion (arxiv covers a sibling)

These cite the Mixtral-8x7B paper (`2401.04088`) but the named models were not
documented in that paper. Mistral has *no* public arxiv paper for `Mistral-Small`,
`Mistral-Large`, or `Mistral-8x3B` (the last does not appear to exist as a
released model).

| Stub model | Cited arxiv | Reality |
|---|---|---|
| Mistral-8x3B | 2401.04088 (Mixtral 8x7B paper) | No public Mistral 8x3B model exists; likely a hallucination |
| Mistral-Small | 2401.04088 | Released via Mistral blog post Feb 2024; no arxiv |
| Mistral-Large | 2401.04088 | Released via Mistral blog post Feb 2024; no arxiv |

Comparable to the existing `Mixtral-8x22B` and `DBRX` handling in
`README.md > Known limitations` — should be relabeled with
`verified_by = "official lab blog post"` once a blog quote is curated.

## Llama-3.2 family (paper does not cover 3.2)

`2407.21783` is "The Llama 3 Herd of Models" and predates the Llama-3.2
release (September 2024). The 3.2 series (1B/3B text + 11B/90B vision) was
released via Meta blog only — there is no arxiv paper.

| Stub | Current arxiv |
|---|---|
| Llama-3.2-1B | 2407.21783 (wrong) |
| Llama-3.2-11B | 2407.21783 (wrong) |
| Llama-3.2-90B | 2407.21783 (wrong) |

## Discovery vs primary source

`Yarn-Llama2-7B-128K` cites `2309.00071` which is the **YaRN technique paper**,
not the Yarn-Llama2 model release. The model is a community fine-tune; its
real source is the HuggingFace model card. Treat as
`verified_by = "official HuggingFace model card"` once curated.

`Vicuna-13B-v1.5` cites `2306.05685` (MT-Bench paper), which evaluates Vicuna
but is not the release source. Vicuna's release source is the LMSYS blog post
and the GitHub repository.

`Alpaca-7B` cites `2303.13496` (a CV paper) — Alpaca was never published as
an arxiv paper. Its release source is the Stanford CRFM blog post and the
`tatsu-lab/stanford_alpaca` GitHub repo.

## Models that may be out-of-scope for KAIG

KAIG's component vocabulary is currently text-LLM focused. The following
multimodal / robotics stubs cite *correct* papers, but the model's main
architectural contribution (vision encoder, action head, cross-modal
projection) has no matching component_uid in the seed:

- `LLaVA-1.5-7B / 13B` (vision-language)
- `Qwen-VL-Chat` (vision-language)
- `InstructBLIP-13B` (vision-language)
- `Kosmos-2` (multimodal)
- `RT-1`, `RT-2` (robotics)

Before extracting these, decide whether to:
1. Add new components (`vit-encoder`, `qformer`, `mlp-projector`, `action-tokens`), or
2. Move them to `out-of-scope` in `README.md` and drop from `seed.json`.

## Abstract-only stubs (no ar5iv HTML)

The pipeline can only fetch the abstract for these — verbatim claim extraction
is sparse:

- `Qwen1` (2309.16609)
- `PMC-LLaMA-13B` (2304.14454)
- `Meditron-70B` (2311.16079)
- `GigaVerbo-7B` (2402.19535)

Try direct PDF download (set `verified_by = "PDF direct download verified"`)
or relabel to the HuggingFace model card source.
