import snapshot from "./snapshot.json";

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

// Offline snapshot is regenerated with:
//   python scripts/build_snapshot.py > frontend/src/snapshot.json
// (or inline equivalent in frontend/README.md)
// It bundles the live `atlas.py demo` output plus catalog reports so the
// frontend remains usable when the live backend is unreachable.

type SnapshotShape = {
  bundle_id: string;
  title: string;
  demo: DemoBundle;
  reports: Record<string, AtlasReport>;
  caveat: string;
};

const SNAPSHOT = snapshot as SnapshotShape;
const OFFLINE_DEMO_BUNDLE: DemoBundle = SNAPSHOT.demo;
const OFFLINE_REPORTS: Record<string, AtlasReport> = SNAPSHOT.reports;

function reportFromSnapshot(prefix: string): AtlasReport | null {
  for (const [key, report] of Object.entries(OFFLINE_REPORTS)) {
    if (key.toLowerCase().startsWith(prefix)) {
      return report;
    }
  }
  return null;
}

function fallbackReport(report_id: string, title: string, answer: string): AtlasReport {
  return {
    report_id,
    title,
    answer,
    evidence: [],
    caveats: ["Offline snapshot does not include this exact endpoint. Start Atlas for live data."],
    next_actions: ["Run python scripts/atlas.py serve --host 127.0.0.1 --port 8765."],
    supporting_queries: ["python scripts/atlas.py demo"],
  };
}

function offlineReportFor(path: string): AtlasReport {
  const normalized = path.toLowerCase();

  // Exact match against bundled snapshot keys first.
  for (const [key, report] of Object.entries(OFFLINE_REPORTS)) {
    if (key.toLowerCase() === normalized) {
      return report;
    }
  }

  // Prefix routing for the demo-spine endpoints.
  const demoReports = OFFLINE_DEMO_BUNDLE.reports;
  const findDemo = (id: string) => demoReports.find((r) => r.report_id === id);

  if (normalized.startsWith("/taxonomy"))
    return OFFLINE_REPORTS["/taxonomy"] ?? fallbackReport("taxonomy", "Taxonomy", "Offline taxonomy unavailable.");
  if (normalized.startsWith("/claims/queue"))
    return OFFLINE_REPORTS["/claims/queue"] ?? fallbackReport("claim-queue", "Claim Review Queue", "Offline claim queue unavailable.");
  if (normalized.startsWith("/models"))
    return reportFromSnapshot("/models") ?? fallbackReport("model-catalog", "Model Catalog", "Offline model catalog unavailable.");
  if (normalized.startsWith("/components"))
    return reportFromSnapshot("/components") ?? fallbackReport("component-catalog", "Component Catalog", "Offline component catalog unavailable.");
  if (normalized.startsWith("/evidence"))
    return reportFromSnapshot("/evidence") ?? fallbackReport("evidence", "Evidence Claims", "Offline evidence unavailable.");
  if (normalized.startsWith("/sources"))
    return findDemo("source-discovery") ?? fallbackReport("source-discovery", "Source Discovery", "Offline source discovery unavailable.");
  if (normalized.startsWith("/core") || normalized.startsWith("/ask"))
    return findDemo("convergent-core") ?? fallbackReport("convergent-core", "Convergent Core", "Offline core report unavailable.");
  if (normalized.startsWith("/component") || normalized.startsWith("/timeline"))
    return findDemo("component-timeline") ?? fallbackReport("component-timeline", "Component Timeline", "Offline timeline unavailable.");
  if (normalized.startsWith("/compare") || normalized.startsWith("/diff"))
    return findDemo("pairwise-diff") ?? fallbackReport("pairwise-diff", "Pairwise Diff", "Offline diff unavailable.");
  if (normalized.startsWith("/novelty"))
    return findDemo("novelty-score") ?? fallbackReport("novelty", "Novelty", "Offline novelty unavailable.");
  if (normalized.startsWith("/benchmark-risk"))
    return findDemo("benchmark-risk") ?? fallbackReport("benchmark-risk", "Benchmark Risk", "Offline benchmark risk unavailable.");

  return fallbackReport(
    "offline-fallback",
    "Offline Demo Report",
    "The live Atlas backend is unavailable, so KAIG is showing a bundled offline-safe fallback report.",
  );
}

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
  return {
    report_id: "claim-preview",
    title: "Claim PR Preview",
    answer: "Generated an offline claim contribution preview. Start Atlas for full reference validation.",
    evidence: [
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
    caveats: ["Offline preview is a demo fallback, not final validation."],
    next_actions: ["Start Atlas and regenerate before opening a PR."],
    supporting_queries: ["python scripts/validate_claims.py"],
  };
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
