# Source Discovery Queue

Tavily is allowed for source discovery, but its results are discovery leads only.
Claims still require direct reading of primary or official sources with exact
sections and verbatim quotes.

## Existing Packets

- `research_packets/olmo-2.sources.json`
- `research_packets/mistral-nemo-12b.sources.json`
- `research_packets/nemotron-4-340b.sources.json`
- `research_packets/llama-3-1-nemotron-70b-instruct.sources.json`
- `research_packets/nemotron-mini-4b.sources.json`
- `research_packets/nemotron-h.sources.json`
- `research_packets/qwen3-235b-a22b.sources.json`
- `research_packets/deepseek-r1-0528.sources.json`
- `research_packets/qwq-32b.sources.json`

## Generated Overnight

- `research_packets/falcon-40b.sources.json`
- `research_packets/falcon-7b.sources.json`
- `research_packets/command-r.sources.json`
- `research_packets/phi-1.sources.json`
- `research_packets/phi-2.sources.json`
- `research_packets/phi-3-5-moe.sources.json`
- `research_packets/llama-3-1.sources.json`
- `research_packets/qwen1.sources.json`
- `research_packets/qwen1-5.sources.json`
- `research_packets/deepseek-coder-v2.sources.json`

## Recommended Curation Order

1. `nemotron-h.sources.json`: NVIDIA hybrid Mamba/Transformer branch; primary arxiv report and official HF cards are present.
2. `llama-3-1-nemotron-70b-instruct.sources.json`: high benchmark alignment variant; official HF evidence, but likely mostly lineage/reward-model claims.
3. `qwen3-235b-a22b.sources.json`: benchmark-leading open MoE; already represented as Qwen3-235B, use packet for A22B/2507 follow-up only.
4. `deepseek-r1-0528.sources.json`: open MIT reasoning refresh; already represented as DeepSeek-R1, use packet for versioned benchmark update only.
5. `qwq-32b.sources.json`: open reasoning model with official HF/GitHub sources; curate if it adds a distinct Qwen reasoning branch.
6. `nemotron-mini-4b.sources.json`: NVIDIA compression/distillation branch; useful if focusing on small/on-device lineage.
7. `command-r.sources.json`: likely distinct RAG/tool-use architecture story.
8. `phi-3-5-moe.sources.json`: useful MoE extension of Phi lineage.
9. `deepseek-coder-v2.sources.json`: specialist MoE/code lineage.
10. `falcon-40b.sources.json`: fills Falcon family before Falcon-180B.
11. `falcon-7b.sources.json`: pairs with Falcon-40B for architecture-family comparison.
12. `phi-1.sources.json`: earliest synthetic-data lineage anchor.
13. `phi-2.sources.json`: synthetic-data lineage before Phi-3/Phi-4.
14. `llama-3-1.sources.json`: long-context RoPE extension.
15. `qwen1.sources.json`: earliest Qwen family lineage anchor.
16. `qwen1-5.sources.json`: fills Qwen family lineage gap.

## Benchmark-Screened Open Candidates

These packets were generated after checking public benchmark/leaderboard leads, then filtering for official open/open-weight sources:

- `Nemotron-H` — open NVIDIA family with arxiv:2504.03624 and official HuggingFace releases; priority NVIDIA next target.
- `Qwen3-235B-A22B` — official Qwen HuggingFace card and arxiv:2505.09388; already covered at family level, but versioned 2507 checkpoints may deserve benchmark rows.
- `DeepSeek-R1-0528` — MIT license on official HuggingFace model card; treat as versioned DeepSeek-R1 refresh rather than a new architecture unless the source shows new components.
- `QwQ-32B` — official Qwen HuggingFace/GitHub evidence; likely a reasoning-branch model with limited architecture novelty.
- `Llama-3.1-Nemotron-70B-Instruct` — official NVIDIA HuggingFace evidence; high alignment benchmark scores, but mostly inherits Llama 3.1 architecture.

## Rules

- Do not treat Tavily snippets as evidence.
- Prefer arxiv/ar5iv primary reports first.
- Use official HuggingFace or GitHub only for official fallback/config evidence.
- Do not write `seed/seed.json` while another curation agent is active unless
  explicitly taking over that lane.
- Run validators and tests after any curation write.
