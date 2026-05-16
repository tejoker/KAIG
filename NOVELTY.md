# KAIG Novelty Report

Auto-generated from `seed/seed.json`. Regenerate with: `python scripts/novelty.py --format markdown > NOVELTY.md`.

Last generated: 2026-05-16. 86 models / 319 claims.

Bucket definitions:

- **INTRODUCES** -- component first claimed by this model.
- **MODIFIES** -- inherited component changed at this node.
- **REMOVES** -- inherited component dropped at this node.
- **REUSES (new)** -- REUSES of a component no ancestor claimed; effective adoption.
- **REUSES (carried)** -- REUSES of a component every ancestor in the chain already had.

Architecturally novel models: **46**. Reuse-only (alias candidates): **36**. Already aliased: **4**.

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
- parents: (root)
- INTRODUCES: alibi-pe
- REUSES (new): rms-norm, sentencepiece-bpe, swiglu-ffn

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

### Mistral-7B (2023) -- Mistral AI
- parents: LLaMA-1, LLaMA-2
- INTRODUCES: grouped-query-attention, multi-head-attention, sliding-window-attention
- REUSES (carried): rms-norm, rope, sentencepiece-bpe, swiglu-ffn

### Openchat-3.5-7B (2023) -- OpenChat
- parents: Mistral-7B
- INTRODUCES: reward-aware-preference-optimization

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
- parents: (root)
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
- parents: (root)
- INTRODUCES: sliding-window-attention
- REUSES (new): swiglu-ffn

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

## Already aliased (alias_of pointer set)

These models declare no independent architectural delta and point at a base model via `alias_of`. They appear here for reference but do not appear in the architecturally-novel or alias-candidate lists below.

- Llama-2-13B-Chat -> alias_of LLaMA-2
- Llama-2-70B-Chat -> alias_of LLaMA-2
- Dbrx-Instruct -> alias_of DBRX
- Yi-34B-Chat -> alias_of Yi-34B

## Reuse-only models (alias candidates)

These models inherit everything from their parent with no INTRODUCES/MODIFIES/REMOVES. Consider replacing with an `alias_of` pointer or documenting why the separate node exists (weights differ, fine-tune, scaled variant).

- OPT-175B -> GPT-3 (5 REUSES claims all carried forward)
- Alpaca-7B -> LLaMA-1 (1 REUSES claim all carried forward)
- BloombergGPT-50B -> BLOOM-176B (3 REUSES claims all carried forward)
- Falcon-40B -> Falcon-180B (3 REUSES claims (1 carried, 2 new at this node))
- Falcon-7B -> Falcon-180B (3 REUSES claims (2 carried, 1 new at this node))
- InstructBLIP-13B -> Vicuna-13B-v1.5 (3 REUSES claims, none inherited from parent)
- MedAlpaca-13B -> LLaMA-1 (1 REUSES claim all carried forward)
- Minerva-62B -> (no parent) (1 REUSES claim, none inherited from parent)
- OpenLLaMA-7B-v2 -> LLaMA-1 (1 REUSES claim all carried forward)
- Orca-2-13B -> LLaMA-2 (1 REUSES claim all carried forward)
- Orca-2-7B -> LLaMA-2 (1 REUSES claim all carried forward)
- Qwen-VL-Chat -> (no parent) (2 REUSES claims, none inherited from parent)
- RT-2 -> RT-1 (2 REUSES claims (1 carried, 1 new at this node))
- Upstage-Solar-10.7B -> Mistral-7B (1 REUSES claim all carried forward)
- Vicuna-13B-v1.5 -> LLaMA-2 (1 REUSES claim all carried forward)
- WizardLM-70B -> LLaMA-2 (1 REUSES claim all carried forward)
- Arctic -> (no parent) (2 REUSES claims, none inherited from parent)
- Aya-23-8B -> Command-R (1 REUSES claim all carried forward)
- BioMistral-7B -> Mistral-7B (1 REUSES claim all carried forward)
- CodeQwen1.5-7B -> (no parent) (2 REUSES claims, none inherited from parent)
- Command-R -> (no parent) (1 REUSES claim, none inherited from parent)
- Command-R-Plus -> Command-R (1 REUSES claim all carried forward)
- DeepSeek-Coder-V2-236B -> DeepSeek-V2 (4 REUSES claims all carried forward)
- DeepSeek-LLM-7B-Chat -> DeepSeek-LLM-67B (4 REUSES claims all carried forward)
- Llama-3.2-11B -> LLaMA-3.1-8B (2 REUSES claims all carried forward)
- Llama-3.2-1B -> LLaMA-3.1-8B (3 REUSES claims (2 carried, 1 new at this node))
- Llama-3.2-90B -> LLaMA-3.1-70B (2 REUSES claims all carried forward)
- Mathstral-7B -> Mistral-7B (1 REUSES claim all carried forward)
- Mistral-Large -> Mistral-7B (1 REUSES claim all carried forward)
- Mistral-Small -> Mistral-7B (1 REUSES claim all carried forward)
- Mixtral-8x22B -> Mixtral-8x7B (6 REUSES claims all carried forward)
- Qwen1.5-14B -> (no parent) (1 REUSES claim, none inherited from parent)
- Qwen1.5-72B -> (no parent) (2 REUSES claims, none inherited from parent)
- Qwen2-57B-A14B -> (no parent) (5 REUSES claims, none inherited from parent)
- SeaLLM-7B -> Mistral-7B (1 REUSES claim all carried forward)
- TinyLlama-1.1B -> LLaMA-2 (5 REUSES claims all carried forward)

