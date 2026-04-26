# Node & Edge Specification

The machine-checkable structural schema lives in `schema/seed.schema.json`. This document explains the semantic intent behind those fields and the graph model.

## Nodes

### Model
| Property | Type | Required | Description |
|----------|------|----------|-------------|
| name | string | yes | Canonical name e.g. "Mistral-7B" |
| year | int | yes | Publication year |
| org | string | yes | Originating organization |
| params_total_B | float | no | Total parameters in billions |
| params_active_B | float | no | Active params (MoE models) |
| context_length | int | no | Max context tokens |
| arxiv_id | string | yes | Primary paper arxiv ID |
| architecture | string | yes | "dense" or "moe" |
| license | string | no | e.g. "Apache-2.0", "LLaMA Community" |
| benchmark_protocols | object[] | no | Structured benchmark entries: benchmark, shots, harness, source, score |

### Component
| Property | Type | Required | Description |
|----------|------|----------|-------------|
| uid | string | yes | Slug e.g. "rope-positional-encoding" |
| name | string | yes | Human name e.g. "RoPE" |
| type | string | yes | `attention` \| `norm` \| `pe` \| `tokenizer` \| `ffn` \| `training_obj` \| `optimizer` \| `data` \| `arch` \| `ssm` |
| description | string | yes | One-sentence technical description |
| introduced_in | string | no | arxiv_id of origin paper if pre-existing |

### Paper
| Property | Type | Required | Description |
|----------|------|----------|-------------|
| arxiv_id | string | yes | e.g. "1706.03762" |
| title | string | yes | Full paper title |
| year | int | yes | Publication year |
| authors | string[] | no | Author list |
| url | string | no | Full arxiv URL |
| review | object | no | Editorial review (see Paper Review schema below) |

#### Paper Review schema (optional, technique papers only)
| Property | Type | Required | Description |
|----------|------|----------|-------------|
| core_claim | string | yes | One sentence: what the paper claims to show |
| method | string | yes | How it works technically |
| key_result | string | yes | The main empirical result and its magnitude |
| limitation | string | yes | Scope limits, caveats, or what the paper does not show |
| ecosystem_impact | string | yes | How widely adopted, by whom, and what it enabled |
| reviewer_confidence | string | yes | `high` / `medium` / `low` — how carefully the reviewer read the paper |
| reviewed_at | string | yes | Date in YYYY-MM-DD |

### Citation
Reified edge — represents a specific claim in a paper section.
| Property | Type | Required | Description |
|----------|------|----------|-------------|
| uid | string | yes | "{model_name}-{component_uid}-{rel_type}" |
| component_uid | string | yes | References the Component node this claim is about |
| rel | string | yes | `INTRODUCES` \| `REUSES` \| `MODIFIES` \| `REMOVES` |
| arxiv_id | string | yes | Paper where claim lives |
| section | string | yes | e.g. "§3.2" |
| table | string | no | e.g. "Table 3" |
| quote | string | yes | Verbatim sentence from paper |
| verified_at | string | yes | Verification date in `YYYY-MM-DD` |
| verified_by | string | yes | Verification provenance (e.g. `ar5iv HTML`) |
| lineage_justification | string | conditional | Required when `rel=INTRODUCES` but an ancestor already introduced the same `component_uid` |

Allowed `verified_by` values (strict vocabulary):

- `ar5iv HTML` — high confidence
- `PDF direct download verified` — high confidence
- `Meta blog — arxiv paper withdrawn` — low confidence
- `arxiv abstract — paper withdrawn` — low confidence
- `huggingface.co/tiiuae/falcon-180B model card` — medium confidence
- `huggingface.co/mistralai/Mixtral-8x22B model card` — medium confidence
- `databricks.com blog post verified` — medium confidence

## Edges

### Model → Model
| Type | Properties | Meaning |
|------|-----------|---------|
| DERIVES_FROM | year_gap: int | Direct architectural lineage — multiple allowed (e.g. Mistral derives from both LLaMA-1 and LLaMA-2) |

### Model → Component (via Citation)
| Type | Meaning |
|------|---------|
| INTRODUCES | First use of this component |
| REMOVES | Explicitly drops a prior component |
| MODIFIES | Changes parameters/behavior of existing component |
| REUSES | Adopts unchanged from prior work |

### Citation → Component
| Type | Meaning |
|------|---------|
| ABOUT | This citation supports a claim about this component |

### Citation → Paper
| Type | Meaning |
|------|---------|
| SOURCED_FROM | The paper+section backing this claim |

### Model → Citation
| Type | Meaning |
|------|---------|
| HAS_CLAIM | Model makes this architectural claim |
