# KAIG Novelty Report

Auto-generated from `seed/seed.json`. Regenerate with: `python scripts/novelty.py --format markdown > NOVELTY.md`.

Last generated: 2026-05-17. 116 models / 435 claims.

Bucket definitions:

- **INTRODUCES** -- component first claimed by this model.
- **MODIFIES** -- inherited component changed at this node.
- **REMOVES** -- inherited component dropped at this node.
- **REUSES (new)** -- REUSES of a component no ancestor claimed; effective adoption.
- **REUSES (carried)** -- REUSES of a component every ancestor in the chain already had.

Architecturally novel models: **73**. Reuse-only (alias candidates): **20**. Already aliased: **23**.

## Architecturally novel models (INTRODUCES/MODIFIES/REMOVES present)

### Transformer (2017) -- Google
- parents: (root)
- INTRODUCES: absolute-positional-encoding, layer-norm-post, multi-head-attention, relu-ffn

### GPT-2 (2019) -- OpenAI
- parents: Transformer
- INTRODUCES: bpe-tokenizer, decoder-only-arch, gelu-ffn, learned-absolute-pe, pre-layer-norm
- REMOVES: absolute-positional-encoding, layer-norm-post

### GPT-3 (2020) -- OpenAI
- parents: GPT-2
- MODIFIES: multi-head-attention
- REUSES (new): causal-lm-objective
- REUSES (carried): decoder-only-arch, gelu-ffn, learned-absolute-pe, multi-head-attention, pre-layer-norm

### BLOOM-176B (2022) -- BigScience
- parents: GPT-3
- INTRODUCES: alibi-pe, bloom-bpe, embedding-layer-norm
- REMOVES: learned-absolute-pe
- REUSES (carried): gelu-ffn, pre-layer-norm

### GPT-NeoX-20B (2022) -- EleutherAI
- parents: GPT-3
- INTRODUCES: parallel-attn-ffn, rope
- REMOVES: learned-absolute-pe
- REUSES (carried): bpe-tokenizer, causal-lm-objective, gelu-ffn, pre-layer-norm

### RT-1 (2022) -- Google DeepMind
- parents: (root)
- INTRODUCES: action-token-discretization

### Baichuan2-13B-Chat (2023) -- Baichuan
- parents: Transformer
- INTRODUCES: alibi-pe
- REUSES (new): rms-norm, sentencepiece-bpe, swiglu-ffn

### BloombergGPT-50B (2023) -- Bloomberg
- parents: BLOOM-176B
- INTRODUCES: finpile-domain-corpus
- REUSES (carried): alibi-pe, bpe-tokenizer, decoder-only-arch

### Code-Llama (2023) -- Meta
- parents: LLaMA-2
- INTRODUCES: fill-in-the-middle-objective
- REUSES (carried): causal-lm-objective, grouped-query-attention, rms-norm, rope, swiglu-ffn

### CodeLlama-34B (2023) -- Meta
- parents: LLaMA-2
- INTRODUCES: fill-in-the-middle-objective
- MODIFIES: rope
- REUSES (carried): sentencepiece-bpe

### Falcon-180B (2023) -- TII
- parents: GPT-3
- INTRODUCES: falcon-tokenizer, gelu-ffn, multi-query-attention
- REUSES (new): rms-norm, rope

### Falcon-7B (2023) -- TII
- parents: Falcon-180B
- MODIFIES: parallel-attn-ffn
- REUSES (new): parallel-attn-ffn
- REUSES (carried): multi-query-attention, rope

### InstructBLIP-13B (2023) -- Salesforce
- parents: Vicuna-13B-v1.5
- MODIFIES: qformer
- REUSES (new): linear-vision-projector, qformer, vit-encoder

### Jais-30B (2023) -- Core42
- parents: GPT-3
- INTRODUCES: alibi-pe
- REUSES (new): swiglu-ffn
- REUSES (carried): bpe-tokenizer, decoder-only-arch

### Kosmos-2 (2023) -- Microsoft
- parents: (root)
- INTRODUCES: action-token-discretization
- REUSES (new): interleaved-vision-language-tokens

### LLaMA-1 (2023) -- Meta
- parents: GPT-3
- INTRODUCES: adamw-optimizer, rms-norm, sentencepiece-bpe, swiglu-ffn
- REMOVES: learned-absolute-pe, pre-layer-norm, relu-ffn
- REUSES (new): rope

### LLaMA-2 (2023) -- Meta
- parents: LLaMA-1
- INTRODUCES: grouped-query-attention
- MODIFIES: grouped-query-attention
- REUSES (carried): adamw-optimizer, rms-norm, rope, sentencepiece-bpe, swiglu-ffn

### LLaVA-1.5-13B (2023) -- LMSYS
- parents: LLaMA-2
- INTRODUCES: mlp-vision-projector
- REUSES (new): vit-encoder

### LLaVA-1.5-7B (2023) -- LMSYS
- parents: LLaMA-2
- INTRODUCES: mlp-vision-projector
- REUSES (new): vit-encoder

### Minerva-62B (2023) -- Google DeepMind
- parents: (root)
- INTRODUCES: quantitative-reasoning-corpus
- REUSES (new): decoder-only-arch

### Mistral-7B (2023) -- Mistral AI
- parents: LLaMA-1, LLaMA-2
- INTRODUCES: grouped-query-attention, multi-head-attention, sliding-window-attention
- REUSES (carried): rms-norm, rope, sentencepiece-bpe, swiglu-ffn

### Openchat-3.5-7B (2023) -- OpenChat
- parents: Mistral-7B
- INTRODUCES: reward-aware-preference-optimization

### Orca-2-13B (2023) -- Microsoft
- parents: LLaMA-2
- INTRODUCES: cautious-reasoning-tuning
- REUSES (carried): sentencepiece-bpe

### Qwen-VL-Chat (2023) -- Alibaba
- parents: Qwen1.5-7B
- INTRODUCES: single-layer-cross-attn-vision-adapter
- REUSES (new): interleaved-vision-language-tokens, vit-encoder

### RT-2 (2023) -- Google DeepMind
- parents: RT-1
- INTRODUCES: vlm-co-fine-tune-vla
- REUSES (new): vit-encoder
- REUSES (carried): action-token-discretization

### Upstage-Solar-10.7B (2023) -- Upstage
- parents: Mistral-7B
- INTRODUCES: depth-up-scaling
- REUSES (carried): decoder-only-arch

### WizardLM-70B (2023) -- Microsoft
- parents: LLaMA-2
- INTRODUCES: evol-instruct-objective
- REUSES (carried): decoder-only-arch

### BioMistral-7B (2024) -- BioMistral
- parents: Mistral-7B
- INTRODUCES: pubmed-central-domain-corpus
- REUSES (carried): decoder-only-arch

### Command-R (2024) -- Cohere
- parents: Transformer
- INTRODUCES: grounded-generation-tuning, multi-step-tool-use-tuning, single-step-tool-use-tuning
- REUSES (new): decoder-only-arch

### DBRX (2024) -- Databricks
- parents: Mixtral-8x7B
- MODIFIES: sparse-moe-ffn
- REUSES (new): pre-layer-norm, tiktoken-bpe
- REUSES (carried): grouped-query-attention, rope

### DeepSeek-LLM-67B (2024) -- DeepSeek AI
- parents: LLaMA-2
- INTRODUCES: grouped-query-attention, tiktoken-bpe
- REUSES (carried): adamw-optimizer, causal-lm-objective, rms-norm, rope, swiglu-ffn

### DeepSeek-V2 (2024) -- DeepSeek AI
- parents: DeepSeek-LLM-67B
- INTRODUCES: mla-attention, sparse-moe-ffn
- MODIFIES: rms-norm, rope
- REMOVES: grouped-query-attention
- REUSES (carried): causal-lm-objective, swiglu-ffn, tiktoken-bpe

### Gemma-2 (2024) -- Google DeepMind
- parents: LLaMA-1, Mistral-7B
- INTRODUCES: geglu-ffn, interleaved-local-global-attention, knowledge-distillation, logit-soft-capping
- MODIFIES: sentencepiece-bpe
- REMOVES: swiglu-ffn
- REUSES (carried): grouped-query-attention, rms-norm, rope

### Jamba (2024) -- AI21 Labs
- parents: Mixtral-8x7B, Mistral-7B
- INTRODUCES: selective-ssm
- REUSES (carried): grouped-query-attention, rms-norm, rope, sparse-moe-ffn, swiglu-ffn

### LLaMA-3 (2024) -- Meta
- parents: LLaMA-2
- INTRODUCES: tiktoken-bpe
- MODIFIES: rope
- REMOVES: sentencepiece-bpe
- REUSES (carried): adamw-optimizer, grouped-query-attention, rms-norm, swiglu-ffn

### LLaMA-3.1-405B (2024) -- Meta
- parents: LLaMA-3.1-8B
- MODIFIES: rope
- REUSES (carried): adamw-optimizer, decoder-only-arch, grouped-query-attention, swiglu-ffn, tiktoken-bpe

### LLaMA-3.1-70B (2024) -- Meta
- parents: LLaMA-3.1-8B
- MODIFIES: rope
- REUSES (carried): decoder-only-arch, grouped-query-attention, swiglu-ffn, tiktoken-bpe

### LLaMA-3.1-8B (2024) -- Meta
- parents: LLaMA-3
- MODIFIES: rope
- REUSES (carried): decoder-only-arch, grouped-query-attention, swiglu-ffn, tiktoken-bpe

### Llama-3.2-11B (2024) -- Meta
- parents: LLaMA-3.1-8B
- INTRODUCES: vit-cross-attention-adapter
- REUSES (new): vit-encoder
- REUSES (carried): decoder-only-arch, grouped-query-attention

### Mistral-Nemo-12B (2024) -- Mistral AI
- parents: Mistral-7B
- INTRODUCES: tekken-tokenizer
- MODIFIES: rope
- REUSES (carried): grouped-query-attention, rms-norm, swiglu-ffn

### Mixtral-8x7B (2024) -- Mistral AI
- parents: Mistral-7B
- INTRODUCES: sparse-moe-ffn
- REUSES (carried): grouped-query-attention, rms-norm, sentencepiece-bpe, sliding-window-attention, swiglu-ffn

### Nemotron-4-340B-Instruct (2024) -- NVIDIA
- parents: Transformer
- INTRODUCES: reward-aware-preference-optimization
- REUSES (new): grouped-query-attention, rope, sentencepiece-bpe, squared-relu-ffn

### OLMo-7B (2024) -- AllenAI
- parents: LLaMA-1
- MODIFIES: pre-layer-norm
- REUSES (new): pre-layer-norm
- REUSES (carried): bpe-tokenizer, rope, swiglu-ffn

### Phi-3-Small (2024) -- Microsoft
- parents: Phi-3-mini
- INTRODUCES: sliding-window-attention
- MODIFIES: grouped-query-attention
- REUSES (carried): decoder-only-arch, synthetic-data-training

### Phi-3-mini (2024) -- Microsoft
- parents: LLaMA-2
- INTRODUCES: synthetic-data-training
- REUSES (carried): rms-norm, rope, sentencepiece-bpe, swiglu-ffn

### Phi-4 (2024) -- Microsoft
- parents: Phi-3-mini
- INTRODUCES: tiktoken-bpe
- MODIFIES: rope, synthetic-data-training
- REMOVES: sentencepiece-bpe, sliding-window-attention
- REUSES (carried): rms-norm, swiglu-ffn

### Qwen-2.5 (2024) -- Alibaba
- parents: LLaMA-2, LLaMA-3
- INTRODUCES: tiktoken-bpe
- MODIFIES: rope
- REUSES (carried): grouped-query-attention, rms-norm, swiglu-ffn

### Qwen1.5-7B (2024) -- Alibaba
- parents: Transformer
- INTRODUCES: sliding-window-attention
- REUSES (new): swiglu-ffn

### Qwen2-57B-A14B (2024) -- Alibaba
- parents: Qwen-2.5
- MODIFIES: sparse-moe-ffn
- REUSES (new): sparse-moe-ffn
- REUSES (carried): grouped-query-attention, rms-norm, rope, swiglu-ffn

### Qwen2.5-Coder-32B (2024) -- Alibaba
- parents: Qwen-2.5
- MODIFIES: rope
- REUSES (carried): decoder-only-arch

### Swallow-13B (2024) -- TokyoTech
- parents: LLaMA-2
- MODIFIES: sentencepiece-bpe
- REUSES (carried): decoder-only-arch

### Yarn-Llama2-7B-128K (2024) -- NTK Research
- parents: LLaMA-2
- MODIFIES: rope

### Yi-34B (2024) -- 01.AI
- parents: LLaMA-2
- MODIFIES: sentencepiece-bpe
- REUSES (carried): grouped-query-attention, rms-norm, rope, swiglu-ffn

### DeepSeek-R1 (2025) -- DeepSeek AI
- parents: DeepSeek-V3
- INTRODUCES: rl-reasoning-objective, synthetic-data-training
- MODIFIES: rl-reasoning-objective
- REUSES (carried): mla-attention, rms-norm, sparse-moe-ffn, tiktoken-bpe

### DeepSeek-V3 (2025) -- DeepSeek AI
- parents: DeepSeek-V2
- INTRODUCES: multi-token-prediction, sparse-moe-ffn
- REUSES (carried): mla-attention, rms-norm, sparse-moe-ffn, swiglu-ffn, tiktoken-bpe

### Gemma-3 (2025) -- Google DeepMind
- parents: Gemma-2
- INTRODUCES: qk-norm
- MODIFIES: interleaved-local-global-attention, rope, sentencepiece-bpe, sliding-window-attention
- REMOVES: logit-soft-capping
- REUSES (carried): geglu-ffn, grouped-query-attention, rms-norm

### LLaMA-4 (2025) -- Meta
- parents: LLaMA-3
- INTRODUCES: interleaved-local-global-attention, sparse-moe-ffn
- MODIFIES: rope
- REUSES (carried): rms-norm, swiglu-ffn, tiktoken-bpe

### OLMo-2-13B (2025) -- AllenAI
- parents: OLMo-7B
- INTRODUCES: qk-norm, rms-norm
- MODIFIES: rope, synthetic-data-training
- REUSES (new): tiktoken-bpe
- REUSES (carried): swiglu-ffn

### Qwen3-235B (2025) -- Alibaba
- parents: Qwen-2.5, DeepSeek-V3
- INTRODUCES: rl-reasoning-objective
- MODIFIES: rope
- REUSES (new): qk-norm
- REUSES (carried): grouped-query-attention, rms-norm, sparse-moe-ffn, swiglu-ffn, tiktoken-bpe

### Apple-Foundation-Device-3B (2026) -- unknown
- parents: Transformer
- MODIFIES: rope
- REUSES (new): decoder-only-arch, grouped-query-attention, knowledge-distillation, rms-norm, sentencepiece-bpe, swiglu-ffn

### DeepSeek-Math-7B (2026) -- unknown
- parents: DeepSeek-Coder-33B
- INTRODUCES: grpo-objective
- REUSES (carried): adamw-optimizer, decoder-only-arch

### Falcon-Mamba-7B (2026) -- unknown
- parents: Falcon-7B
- MODIFIES: rms-norm
- REMOVES: multi-head-attention
- REUSES (new): adamw-optimizer, selective-ssm
- REUSES (carried): falcon-tokenizer

### Mamba-2-2.7B (2026) -- unknown
- parents: Mamba-2.8B
- INTRODUCES: state-space-duality
- MODIFIES: selective-ssm

### Mamba-2.8B (2026) -- unknown
- parents: (root)
- INTRODUCES: mamba-block-arch, selective-ssm
- REMOVES: multi-head-attention

### OLMoE-1B-7B (2026) -- unknown
- parents: OLMo-7B
- INTRODUCES: sparse-moe-ffn
- REUSES (new): qk-norm
- REUSES (carried): adamw-optimizer, decoder-only-arch, rms-norm, rope, swiglu-ffn

### OpenELM-1.1B (2026) -- unknown
- parents: Transformer
- INTRODUCES: layer-wise-parameter-scaling
- REUSES (new): decoder-only-arch, grouped-query-attention, rms-norm, rope, sentencepiece-bpe, swiglu-ffn

### Pixtral-12B (2026) -- unknown
- parents: Mistral-Nemo-12B
- INTRODUCES: rope-2d
- REUSES (new): mlp-vision-projector, vit-encoder
- REUSES (carried): decoder-only-arch, rope

### RWKV-7B (2026) -- unknown
- parents: (root)
- INTRODUCES: rwkv-linear-attention, token-shift
- REMOVES: multi-head-attention

### RecurrentGemma-2B (2026) -- unknown
- parents: Gemma-2
- INTRODUCES: griffin-rg-lru
- REUSES (carried): sentencepiece-bpe, sliding-window-attention

### StarCoder2-15B (2026) -- unknown
- parents: StarCoder-15B
- MODIFIES: grouped-query-attention, rope
- REMOVES: learned-absolute-pe, multi-query-attention
- REUSES (carried): bpe-tokenizer, decoder-only-arch, fill-in-the-middle-objective

### StripedHyena-7B (2026) -- unknown
- parents: (root)
- INTRODUCES: hyena-operator
- REMOVES: multi-head-attention

### Tulu-2-DPO-70B (2026) -- unknown
- parents: LLaMA-2
- INTRODUCES: direct-preference-optimization
- REUSES (carried): decoder-only-arch

### WizardCoder-15B (2026) -- unknown
- parents: StarCoder-15B
- INTRODUCES: evol-instruct-objective
- REUSES (carried): decoder-only-arch, multi-query-attention

## Already aliased (alias_of pointer set)

These models declare no independent architectural delta and point at a base model via `alias_of`. They appear here for reference but do not appear in the architecturally-novel or alias-candidate lists below.

- Alpaca-7B -> alias_of LLaMA-1
- Falcon-40B -> alias_of Falcon-180B
- Llama-2-13B-Chat -> alias_of LLaMA-2
- Llama-2-70B-Chat -> alias_of LLaMA-2
- MedAlpaca-13B -> alias_of LLaMA-1
- OpenLLaMA-7B-v2 -> alias_of LLaMA-1
- Vicuna-13B-v1.5 -> alias_of LLaMA-2
- Aya-23-8B -> alias_of Command-R
- CodeQwen1.5-7B -> alias_of Qwen1.5-7B
- Command-R-Plus -> alias_of Command-R
- Dbrx-Instruct -> alias_of DBRX
- DeepSeek-LLM-7B-Chat -> alias_of DeepSeek-LLM-67B
- Mathstral-7B -> alias_of Mistral-7B
- Mistral-Large -> alias_of Mistral-7B
- Mistral-Small -> alias_of Mistral-7B
- Mixtral-8x22B -> alias_of Mixtral-8x7B
- Qwen1.5-14B -> alias_of Qwen1.5-7B
- Qwen1.5-72B -> alias_of Qwen1.5-7B
- SeaLLM-7B -> alias_of Mistral-7B
- Yi-34B-Chat -> alias_of Yi-34B
- Aya-Expanse-32B -> alias_of Command-R
- Hermes-3-70B -> alias_of LLaMA-3.1-70B
- Yi-1.5-34B -> alias_of Yi-34B

## Reuse-only models (alias candidates)

These models inherit everything from their parent with no INTRODUCES/MODIFIES/REMOVES. Consider replacing with an `alias_of` pointer or documenting why the separate node exists (weights differ, fine-tune, scaled variant).

- OPT-175B -> GPT-3 (5 REUSES claims all carried forward)
- Orca-2-7B -> LLaMA-2 (2 REUSES claims (1 carried, 1 new at this node))
- Arctic -> (no parent) (2 REUSES claims, none inherited from parent)
- DeepSeek-Coder-V2-236B -> DeepSeek-V2 (4 REUSES claims all carried forward)
- Llama-3.2-1B -> LLaMA-3.1-8B (3 REUSES claims (2 carried, 1 new at this node))
- Llama-3.2-90B -> LLaMA-3.1-70B (4 REUSES claims (2 carried, 2 new at this node))
- TinyLlama-1.1B -> LLaMA-2 (5 REUSES claims all carried forward)
- CodeGemma-7B -> Gemma-2 (6 REUSES claims (5 carried, 1 new at this node))
- DeepSeek-Coder-33B -> DeepSeek-LLM-67B (7 REUSES claims (6 carried, 1 new at this node))
- DeepSeek-VL-7B -> DeepSeek-LLM-67B (6 REUSES claims (4 carried, 2 new at this node))
- GLM-4-9B -> (no parent) (6 REUSES claims, none inherited from parent)
- Granite-3.0-8B -> (no parent) (2 REUSES claims, none inherited from parent)
- Granite-Code-34B -> Transformer (10 REUSES claims (1 carried, 9 new at this node))
- InternLM-7B -> (no parent) (5 REUSES claims, none inherited from parent)
- InternLM2-20B -> InternLM-7B (7 REUSES claims (5 carried, 2 new at this node))
- Llama-3.3-70B -> LLaMA-3.1-70B (2 REUSES claims all carried forward)
- MPT-30B -> (no parent) (3 REUSES claims, none inherited from parent)
- Phi-2 -> Transformer (3 REUSES claims, none inherited from parent)
- Pythia-12B -> GPT-NeoX-20B (4 REUSES claims all carried forward)
- StarCoder-15B -> (no parent) (5 REUSES claims, none inherited from parent)

