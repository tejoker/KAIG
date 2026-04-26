export type AtlasReport = {
  report_id: string;
  title: string;
  answer: string;
  evidence: Record<string, unknown>[];
  caveats: string[];
  next_actions: string[];
  supporting_queries: string[];
};

export type DemoBundle = {
  bundle_id: string;
  title: string;
  reports: AtlasReport[];
  demo_order: string[];
  caveat: string;
};

export type ClaimPreviewResponse = AtlasReport;

const DEFAULT_API_BASE = "http://127.0.0.1:8765";

export const configuredApiBaseUrl =
  import.meta.env.VITE_ATLAS_API_BASE_URL?.replace(/\/$/, "") || DEFAULT_API_BASE;

const apiCandidates = Array.from(
  new Set([configuredApiBaseUrl, DEFAULT_API_BASE, "http://localhost:8765"]),
);

let resolvedApiBaseUrl: string | null = null;

export function getResolvedApiBaseUrl(): string {
  return resolvedApiBaseUrl || configuredApiBaseUrl;
}

export function hasLiveApiConnection(): boolean {
  return resolvedApiBaseUrl !== null;
}

function offlineReport(
  report_id: string,
  title: string,
  answer: string,
  evidence: Record<string, unknown>[],
  caveats: string[],
  next_actions: string[],
  supporting_queries: string[],
): AtlasReport {
  return { report_id, title, answer, evidence, caveats, next_actions, supporting_queries };
}

const OFFLINE_MODELS = [
  {
    name: "LLaMA-2",
    year: 2023,
    org: "Meta",
    architecture: "dense",
    params_total_B: 70,
    params_active_B: 70,
    context_length: 4096,
    arxiv_id: "2307.09288",
    source_title: "Llama 2: Open Foundation and Fine-Tuned Chat Models",
    source_url: "https://arxiv.org/abs/2307.09288",
    license: "Llama 2 Community License",
    derives_from: [{ parent: "LLaMA-1", reason: "successor with GQA in the 70B variant" }],
    n_claims: 4,
    n_benchmarks: 2,
    has_claims: true,
  },
  {
    name: "LLaMA-3",
    year: 2024,
    org: "Meta",
    architecture: "dense",
    params_total_B: 70,
    params_active_B: 70,
    context_length: 8192,
    arxiv_id: "2407.21783",
    source_title: "The Llama 3 Herd of Models",
    source_url: "https://arxiv.org/abs/2407.21783",
    license: "Llama 3 Community License",
    derives_from: [{ parent: "LLaMA-2", reason: "same family with tokenizer and RoPE updates" }],
    n_claims: 6,
    n_benchmarks: 3,
    has_claims: true,
  },
  {
    name: "DeepSeek-V3",
    year: 2025,
    org: "DeepSeek AI",
    architecture: "moe",
    params_total_B: 671,
    params_active_B: 37,
    context_length: 131072,
    arxiv_id: "2412.19437",
    source_title: "DeepSeek-V3 Technical Report",
    source_url: "https://arxiv.org/abs/2412.19437",
    license: "DeepSeek",
    derives_from: [{ parent: "DeepSeek-V2", reason: "inherits MLA and DeepSeekMoE" }],
    n_claims: 7,
    n_benchmarks: 6,
    has_claims: true,
  },
  {
    name: "Nemotron-4-340B-Instruct",
    year: 2024,
    org: "NVIDIA",
    architecture: "dense",
    params_total_B: 340,
    params_active_B: 340,
    context_length: 4096,
    arxiv_id: "2406.11704",
    source_title: "Nemotron-4 340B Technical Report",
    source_url: "https://arxiv.org/abs/2406.11704",
    license: "NVIDIA Open Model License Agreement",
    derives_from: [],
    n_claims: 5,
    n_benchmarks: 3,
    has_claims: true,
  },
];

const OFFLINE_COMPONENTS = [
  {
    uid: "rope",
    name: "Rotary Positional Embedding (RoPE)",
    type: "pe",
    description: "Encodes token position by rotating Q/K vectors.",
    introduced_in: "2104.09864",
    source_title: "RoFormer",
    source_url: "https://arxiv.org/abs/2104.09864",
    n_orgs: 12,
    n_models: 21,
    first_year: 2022,
    last_year: 2025,
    removed: false,
  },
  {
    uid: "rms-norm",
    name: "RMSNorm",
    type: "norm",
    description: "Root Mean Square normalization without mean-centering.",
    introduced_in: "1910.07467",
    source_title: "Root Mean Square Layer Normalization",
    source_url: "https://arxiv.org/abs/1910.07467",
    n_orgs: 10,
    n_models: 21,
    first_year: 2023,
    last_year: 2025,
    removed: false,
  },
  {
    uid: "grouped-query-attention",
    name: "Grouped-Query Attention (GQA)",
    type: "attention",
    description: "Multiple query heads share fewer key/value heads.",
    introduced_in: "2305.13245",
    source_title: "GQA: Training Generalized Multi-Query Transformer Models",
    source_url: "https://arxiv.org/abs/2305.13245",
    n_orgs: 8,
    n_models: 14,
    first_year: 2023,
    last_year: 2025,
    removed: false,
  },
  {
    uid: "tiktoken-bpe",
    name: "tiktoken BPE",
    type: "tokenizer",
    description: "Large-vocabulary tokenizer used by LLaMA-3 style models.",
    introduced_in: "2407.21783",
    source_title: "The Llama 3 Herd of Models",
    source_url: "https://arxiv.org/abs/2407.21783",
    n_orgs: 4,
    n_models: 8,
    first_year: 2024,
    last_year: 2025,
    removed: false,
  },
];

const OFFLINE_EVIDENCE = [
  {
    model: "LLaMA-3",
    year: 2024,
    org: "Meta",
    component_uid: "tiktoken-bpe",
    component: "tiktoken BPE",
    rel: "INTRODUCES",
    arxiv_id: "2407.21783",
    section: "§2",
    quote: "We train a tokenizer with a vocabulary of 128K tokens.",
    verified_by: "ar5iv HTML",
    source_url: "https://arxiv.org/abs/2407.21783",
  },
  {
    model: "LLaMA-3",
    year: 2024,
    org: "Meta",
    component_uid: "rope",
    component: "Rotary Positional Embedding (RoPE)",
    rel: "MODIFIES",
    arxiv_id: "2407.21783",
    section: "§2",
    quote: "We increase the RoPE base frequency hyperparameter to 500,000.",
    verified_by: "ar5iv HTML",
    source_url: "https://arxiv.org/abs/2407.21783",
  },
  {
    model: "DeepSeek-V3",
    year: 2025,
    org: "DeepSeek AI",
    component_uid: "mla-attention",
    component: "Multi-Head Latent Attention (MLA)",
    rel: "REUSES",
    arxiv_id: "2412.19437",
    section: "§2.1.1",
    quote: "For attention, DeepSeek-V3 adopts the MLA architecture.",
    verified_by: "ar5iv HTML",
    source_url: "https://arxiv.org/abs/2412.19437",
  },
  {
    model: "Nemotron-4-340B-Instruct",
    year: 2024,
    org: "NVIDIA",
    component_uid: "grouped-query-attention",
    component: "Grouped-Query Attention (GQA)",
    rel: "REUSES",
    arxiv_id: "2406.11704",
    section: "§2.2",
    quote: "We also use grouped query attention (GQA).",
    verified_by: "ar5iv HTML",
    source_url: "https://arxiv.org/abs/2406.11704",
  },
];

const OFFLINE_CORE_REPORT = offlineReport(
  "convergent-core",
  "Convergent Core",
  "RoPE and RMSNorm are the strict invariant-core candidates in the verified KAIG slice; GQA and SwiGLU are broader recurrence signals.",
  OFFLINE_COMPONENTS.slice(0, 3),
  ["Offline demo data is a compact snapshot. Start Atlas for the full 106-model dataset."],
  ["Run python scripts/atlas.py core for the live evidence-backed report."],
  ["python scripts/atlas.py core"],
);

const OFFLINE_ROPE_REPORT = offlineReport(
  "component-timeline",
  "RoPE Timeline",
  "RoPE spreads across independent open-model families and is not removed in the verified slice.",
  OFFLINE_EVIDENCE.filter((row) => row.component_uid === "rope"),
  ["This is a fallback snapshot; live Atlas shows the full timeline."],
  ["Use the live component endpoint for all adoption rows."],
  ["python scripts/atlas.py component rope"],
);

const OFFLINE_COMPARE_REPORT = offlineReport(
  "pairwise-diff",
  "LLaMA-2 to LLaMA-3 Diff",
  "The demo diff shows the product point: model releases are treated like commits, with changed components tied to exact source quotes.",
  OFFLINE_EVIDENCE.filter((row) => row.model === "LLaMA-3"),
  ["Offline mode keeps the judge flow available without a backend."],
  ["Start Atlas for the complete LLaMA-2/LLaMA-3 diff."],
  ["python scripts/atlas.py compare --base LLaMA-2 --target LLaMA-3"],
);

const OFFLINE_NOVELTY_REPORT = offlineReport(
  "novelty",
  "DeepSeek-V3 Novelty",
  "DeepSeek-V3 is a high-novelty branch because it combines MLA, sparse MoE, and training-objective changes with quote-backed claims.",
  OFFLINE_EVIDENCE.filter((row) => row.model === "DeepSeek-V3"),
  ["Novelty is a transparent heuristic, not a peer-reviewed metric."],
  ["Use live Atlas for claim counts and scoring details."],
  ["python scripts/atlas.py novelty --model DeepSeek-V3"],
);

const OFFLINE_BENCHMARK_REPORT = offlineReport(
  "benchmark-risk",
  "Benchmark Risk",
  "KAIG warns before comparing mixed benchmark protocols; this is the hygiene most leaderboard demos skip.",
  [
    { benchmark: "MMLU", risk: "mixed shot counts and reported harnesses", source_url: "" },
    { benchmark: "HumanEval", risk: "pass@1 variants and EvalPlus differences", source_url: "" },
  ],
  ["Offline mode shows the warning pattern, not every risk row."],
  ["Use live Atlas before making benchmark claims."],
  ["python scripts/atlas.py benchmark-risk"],
);

const OFFLINE_SOURCES_REPORT = offlineReport(
  "source-discovery",
  "Source Discovery Queue",
  "Tavily packets are leads only. Claims still require direct reading of primary or official sources.",
  [
    {
      packet: "nemotron-h.sources.json",
      model: "Nemotron-H",
      curation_readiness: { score: 100, has_primary_source: true },
      source_url: "https://arxiv.org/abs/2504.03624",
    },
    {
      packet: "qwen3-235b-a22b.sources.json",
      model: "Qwen3-235B-A22B",
      curation_readiness: { score: 90, has_primary_source: true },
      source_url: "https://arxiv.org/abs/2505.09388",
    },
  ],
  ["Discovery snippets are not evidence."],
  ["Open the primary source, then extract section plus verbatim quote."],
  ["python scripts/atlas.py sources"],
);

const OFFLINE_MODEL_CATALOG = offlineReport(
  "model-catalog",
  "Claimed Model Catalog",
  "Offline demo snapshot of claim-backed models.",
  OFFLINE_MODELS,
  ["Start Atlas for the full catalog."],
  ["Use claimed-only filters in the live backend to avoid empty stubs during demos."],
  ["python scripts/atlas.py models --claimed-only --limit 10"],
);

const OFFLINE_COMPONENT_CATALOG = offlineReport(
  "component-catalog",
  "Component Catalog",
  "Offline demo snapshot of recurring architecture components.",
  OFFLINE_COMPONENTS,
  ["Start Atlas for the full component catalog."],
  ["Open a component timeline to inspect source-backed adoption."],
  ["python scripts/atlas.py components --limit 10"],
);

const OFFLINE_EVIDENCE_REPORT = offlineReport(
  "evidence",
  "Evidence Claims",
  "Offline demo snapshot of quote-backed claims.",
  OFFLINE_EVIDENCE,
  ["Quotes are shortened in the fallback snapshot."],
  ["Start Atlas for complete sections, provenance, and all claims."],
  ["python scripts/atlas.py evidence --model LLaMA-3 --component rope"],
);

const OFFLINE_TAXONOMY_REPORT = offlineReport(
  "taxonomy",
  "KAIG Contribution Taxonomy",
  "Allowed enums for claim contributions (offline fallback).",
  [
    {
      rel: ["INTRODUCES", "REUSES", "MODIFIES", "REMOVES"],
      verified_by: [
        "ar5iv HTML",
        "PDF direct download verified",
        "official HuggingFace model card",
        "official HuggingFace config",
        "official GitHub repository",
        "official lab blog post",
      ],
      component_uid_source: "GET /components",
      model_source: "GET /models",
    },
  ],
  ["Offline taxonomy is a compact copy of the live provenance contract."],
  ["Start Atlas for the complete taxonomy."],
  ["python scripts/validate_claims.py"],
);

const OFFLINE_CLAIM_QUEUE_REPORT = offlineReport(
  "claim-queue",
  "Claim Review Queue",
  "Offline mode cannot read local contrib/claims files through the browser bundle, so no queue files are shown.",
  [{ items: [] }],
  ["Start Atlas for live claim queue validation."],
  ["Refresh claim queue after Atlas is running."],
  ["python scripts/validate_claims.py"],
);

const OFFLINE_DEMO_BUNDLE: DemoBundle = {
  bundle_id: "hacknation-demo-offline",
  title: "KAIG Atlas Offline Demo Bundle",
  reports: [
    OFFLINE_CORE_REPORT,
    OFFLINE_ROPE_REPORT,
    OFFLINE_COMPARE_REPORT,
    OFFLINE_NOVELTY_REPORT,
    OFFLINE_BENCHMARK_REPORT,
    OFFLINE_SOURCES_REPORT,
  ],
  demo_order: [
    "convergent-core",
    "component-timeline",
    "pairwise-diff",
    "novelty",
    "benchmark-risk",
    "source-discovery",
  ],
  caveat:
    "Offline fallback snapshot: enough for the judge flow, but start Atlas for the full evidence-backed dataset.",
};

function slugify(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

function todayIsoDate(): string {
  return new Date().toISOString().slice(0, 10);
}

function offlineClaimPreview(payload: Record<string, unknown>): ClaimPreviewResponse {
  const model = String(payload.model ?? "").trim();
  const componentUid = String(payload.component_uid ?? "").trim();
  const rel = String(payload.rel ?? "").trim().toUpperCase();
  const arxivId = String(payload.arxiv_id ?? "").trim();
  const section = String(payload.section ?? "").trim();
  const quote = String(payload.quote ?? "").trim();
  const verifiedBy = String(payload.verified_by ?? "").trim();
  const verifiedAt = todayIsoDate();
  const errors = [
    !model ? "model is required" : "",
    !componentUid ? "component_uid is required" : "",
    !["INTRODUCES", "REUSES", "MODIFIES", "REMOVES"].includes(rel)
      ? "rel must be one of INTRODUCES, REUSES, MODIFIES, REMOVES"
      : "",
    !arxivId ? "arxiv_id is required" : "",
    !section ? "section is required" : "",
    !quote ? "quote is required (verbatim)" : "",
    !verifiedBy ? "verified_by is required" : "",
  ].filter(Boolean);
  const contribution = {
    model,
    claim: {
      uid: `${slugify(model)}-${slugify(componentUid)}-${slugify(rel)}-${verifiedAt}`,
      rel,
      component_uid: componentUid,
      arxiv_id: arxivId,
      section,
      quote,
      verified_at: verifiedAt,
      verified_by: verifiedBy,
    },
  };
  const suggestedPath = `contrib/claims/${slugify(model)}__${slugify(componentUid)}__${slugify(rel)}__${verifiedAt}.json`;
  return offlineReport(
    "claim-preview",
    "Claim PR Preview",
    "Generated an offline claim contribution preview. Start Atlas for full reference validation.",
    [
      {
        errors,
        warnings: ["Offline preview cannot validate model/component/paper references against the live seed."],
        suggested_path: suggestedPath,
        contribution,
        file_content: `${JSON.stringify(contribution, null, 2)}\n`,
        merge_checklist: [
          "Run python scripts/validate_claims.py",
          "Run python scripts/validate.py",
          "Confirm the quote is verbatim from the source.",
        ],
      },
    ],
    ["Offline preview is a demo fallback, not final validation."],
    ["Start Atlas and regenerate before opening a PR."],
    ["python scripts/validate_claims.py"],
  );
}

function offlineReportFor(path: string): AtlasReport {
  const normalized = path.toLowerCase();
  if (normalized.startsWith("/taxonomy")) return OFFLINE_TAXONOMY_REPORT;
  if (normalized.startsWith("/claims/queue")) return OFFLINE_CLAIM_QUEUE_REPORT;
  if (normalized.startsWith("/models")) return OFFLINE_MODEL_CATALOG;
  if (normalized.startsWith("/components")) return OFFLINE_COMPONENT_CATALOG;
  if (normalized.startsWith("/evidence")) return OFFLINE_EVIDENCE_REPORT;
  if (normalized.startsWith("/sources")) return OFFLINE_SOURCES_REPORT;
  if (normalized.startsWith("/core") || normalized.startsWith("/ask")) return OFFLINE_CORE_REPORT;
  if (normalized.startsWith("/component")) return OFFLINE_ROPE_REPORT;
  if (normalized.startsWith("/compare") || normalized.startsWith("/diff")) return OFFLINE_COMPARE_REPORT;
  if (normalized.startsWith("/novelty")) return OFFLINE_NOVELTY_REPORT;
  if (normalized.startsWith("/benchmark-risk")) return OFFLINE_BENCHMARK_REPORT;
  return offlineReport(
    "offline-fallback",
    "Offline Demo Report",
    "The live Atlas backend is unavailable, so KAIG is showing a bundled demo-safe fallback report.",
    [],
    ["Start Atlas for live data."],
    ["Run python scripts/atlas.py serve --host 127.0.0.1 --port 8765."],
    ["python scripts/atlas.py demo"],
  );
}

async function fetchJson<T>(baseUrl: string, path: string): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`);
  if (!response.ok) {
    throw new Error(`${baseUrl}${path} returned HTTP ${response.status}`);
  }
  return response.json() as Promise<T>;
}

async function getJson<T>(path: string): Promise<T> {
  if (resolvedApiBaseUrl) {
    return fetchJson<T>(resolvedApiBaseUrl, path);
  }

  const errors: string[] = [];
  for (const baseUrl of apiCandidates) {
    try {
      const payload = await fetchJson<T>(baseUrl, path);
      resolvedApiBaseUrl = baseUrl;
      return payload;
    } catch (error) {
      errors.push(error instanceof Error ? error.message : String(error));
    }
  }
  throw new Error(errors.join(" | "));
}

async function postJson<T>(path: string, payload: unknown): Promise<T> {
  if (resolvedApiBaseUrl) {
    const response = await fetch(`${resolvedApiBaseUrl}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) throw new Error(`${resolvedApiBaseUrl}${path} returned HTTP ${response.status}`);
    return (await response.json()) as T;
  }
  const errors: string[] = [];
  for (const baseUrl of apiCandidates) {
    try {
      const response = await fetch(`${baseUrl}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error(`${baseUrl}${path} returned HTTP ${response.status}`);
      const data = (await response.json()) as T;
      resolvedApiBaseUrl = baseUrl;
      return data;
    } catch (error) {
      errors.push(error instanceof Error ? error.message : String(error));
    }
  }
  throw new Error(errors.join(" | "));
}

export async function previewClaim(payload: Record<string, unknown>): Promise<ClaimPreviewResponse> {
  try {
    return await postJson<ClaimPreviewResponse>("/claim/preview", payload);
  } catch {
    return offlineClaimPreview(payload);
  }
}

export function getHealth(): Promise<{ ok: boolean; service: string }> {
  return getJson("/health");
}

export async function getDemoBundle(): Promise<DemoBundle> {
  try {
    return await getJson("/demo");
  } catch {
    return OFFLINE_DEMO_BUNDLE;
  }
}

export async function getReport(path: string): Promise<AtlasReport> {
  try {
    return await getJson(path);
  } catch {
    return offlineReportFor(path);
  }
}

export function encodeParam(value: string): string {
  return encodeURIComponent(value.trim());
}
