import { useEffect, useMemo, useState } from "react";

import {
  AtlasReport,
  DemoBundle,
  previewClaim,
  encodeParam,
  configuredApiBaseUrl,
  getDemoBundle,
  getHealth,
  getReport,
  getResolvedApiBaseUrl,
  hasLiveApiConnection,
} from "./api";

const QUICK_ACTIONS = [
  { label: "Core", path: "/core" },
  { label: "RoPE Timeline", path: "/component?uid=rope" },
  { label: "LLaMA Diff", path: "/compare?base=LLaMA-2&target=LLaMA-3" },
  { label: "DeepSeek Novelty", path: "/novelty?model=DeepSeek-V3" },
  { label: "Benchmark Risk", path: "/benchmark-risk" },
  { label: "Source Queue", path: "/sources" },
  { label: "Claimed Models", path: "/models?claimed_only=true&limit=20" },
  { label: "Components", path: "/components?limit=20" },
];

const TABS = [
  { id: "code", label: "Ask" },
  { id: "insights", label: "Explore" },
  { id: "pulls", label: "Contribute" },
  { id: "issues", label: "Review queue" },
  { id: "actions", label: "Roadmap" },
  { id: "api", label: "API" },
] as const;

type TabId = (typeof TABS)[number]["id"];

type CatalogRow = Record<string, unknown>;
type Derivation = { parent: string; reason: string };
type SourceLink = { url: string; title: string; source_class: string; accepted_for: string };

type ModelRow = {
  name: string;
  year: number;
  org: string;
  architecture: string;
  params_total_B: number | null;
  params_active_B: number | null;
  context_length: number | null;
  arxiv_id: string;
  source_title: string | null;
  source_url: string;
  source_links: SourceLink[];
  license: string;
  derives_from: Derivation[];
  n_claims: number;
  n_benchmarks: number;
  has_claims: boolean;
};

type ComponentRow = {
  uid: string;
  name: string;
  type: string;
  description: string;
  introduced_in: string;
  source_title: string | null;
  source_url: string;
  n_orgs: number;
  n_models: number;
  first_year: number | null;
  last_year: number | null;
  removed: boolean;
};

type EvidenceRow = {
  model: string;
  year: number;
  org: string;
  component_uid: string;
  component: string;
  rel: string;
  arxiv_id: string;
  section: string;
  quote: string;
  verified_by: string;
  source_url: string;
};

function asString(value: unknown): string | null {
  return typeof value === "string" && value ? value : null;
}

function asNumber(value: unknown): number | null {
  return typeof value === "number" ? value : null;
}

function asBoolean(value: unknown): boolean {
  return value === true;
}

function asDerivations(value: unknown): Derivation[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const row = item as Record<string, unknown>;
      const parent = asString(row.parent);
      if (!parent) {
        return null;
      }
      return { parent, reason: asString(row.reason) ?? "lineage" };
    })
    .filter(Boolean) as Derivation[];
}

function asSourceLinks(value: unknown): SourceLink[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const row = item as Record<string, unknown>;
      const url = asString(row.url);
      if (!url) {
        return null;
      }
      return {
        url,
        title: asString(row.title) ?? url,
        source_class: asString(row.source_class) ?? "source",
        accepted_for: asString(row.accepted_for) ?? "",
      };
    })
    .filter(Boolean) as SourceLink[];
}

function toModelRow(row: CatalogRow): ModelRow | null {
  const name = asString(row.name);
  const org = asString(row.org);
  const architecture = asString(row.architecture);
  const year = asNumber(row.year);
  if (!name || !org || !architecture || year === null) {
    return null;
  }
  return {
    name,
    year,
    org,
    architecture,
    params_total_B: asNumber(row.params_total_B),
    params_active_B: asNumber(row.params_active_B),
    context_length: asNumber(row.context_length),
    arxiv_id: asString(row.arxiv_id) ?? "",
    source_title: asString(row.source_title),
    source_url: asString(row.source_url) ?? "",
    source_links: asSourceLinks(row.source_links),
    license: asString(row.license) ?? "unknown",
    derives_from: asDerivations(row.derives_from),
    n_claims: asNumber(row.n_claims) ?? 0,
    n_benchmarks: asNumber(row.n_benchmarks) ?? 0,
    has_claims: asBoolean(row.has_claims),
  };
}

function toComponentRow(row: CatalogRow): ComponentRow | null {
  const uid = asString(row.uid);
  const name = asString(row.name);
  const type = asString(row.type);
  const description = asString(row.description);
  if (!uid || !name || !type || !description) {
    return null;
  }
  return {
    uid,
    name,
    type,
    description,
    introduced_in: asString(row.introduced_in) ?? "",
    source_title: asString(row.source_title),
    source_url: asString(row.source_url) ?? "",
    n_orgs: asNumber(row.n_orgs) ?? 0,
    n_models: asNumber(row.n_models) ?? 0,
    first_year: asNumber(row.first_year),
    last_year: asNumber(row.last_year),
    removed: asBoolean(row.removed),
  };
}

function toEvidenceRow(row: CatalogRow): EvidenceRow | null {
  const model = asString(row.model);
  const component = asString(row.component);
  if (!model || !component) {
    return null;
  }
  return {
    model,
    year: asNumber(row.year) ?? 0,
    org: asString(row.org) ?? "",
    component_uid: asString(row.component_uid) ?? component,
    component,
    rel: asString(row.rel) ?? "",
    arxiv_id: asString(row.arxiv_id) ?? "",
    section: asString(row.section) ?? "",
    quote: asString(row.quote) ?? "",
    verified_by: asString(row.verified_by) ?? "",
    source_url: asString(row.source_url) ?? "",
  };
}

function externalLabel(url: string): string {
  if (url.includes("github.com")) {
    return "GitHub";
  }
  if (url.includes("arxiv.org")) {
    return "arXiv";
  }
  if (url.includes("huggingface.co")) {
    return "HuggingFace";
  }
  return "Source";
}

function SourceButton({ url, label }: { url: string; label?: string }) {
  if (!url) {
    return null;
  }
  return (
    <a className="source-button" href={url} target="_blank" rel="noreferrer">
      {label ?? externalLabel(url)}
    </a>
  );
}

function SourceLinks({ model }: { model: ModelRow }) {
  const links = [
    ...(model.source_url
      ? [{ url: model.source_url, title: model.source_title ?? "Primary paper", source_class: "primary", accepted_for: "" }]
      : []),
    ...model.source_links,
  ];
  const uniqueLinks = Array.from(new Map(links.map((link) => [link.url, link])).values()).slice(0, 8);
  if (uniqueLinks.length === 0) {
    return <span className="muted">No source links indexed yet.</span>;
  }
  return (
    <div className="source-chip-row">
      {uniqueLinks.map((link) => (
        <a key={link.url} className="source-chip" href={link.url} target="_blank" rel="noreferrer" title={link.title}>
          <strong>{externalLabel(link.url)}</strong>
          <span>{link.source_class.replace(/_/g, " ")}</span>
        </a>
      ))}
    </div>
  );
}

function JsonBlock({ value }: { value: unknown }) {
  return <pre className="json-block">{JSON.stringify(value, null, 2)}</pre>;
}

function ComponentTimelineView({ report }: { report: AtlasReport }) {
  const timelineRoot = report.evidence.find((row) => Array.isArray(row.timeline));
  if (!timelineRoot) {
    return null;
  }
  const timeline = (timelineRoot.timeline as CatalogRow[]) ?? [];
  const firstUse = timelineRoot.first_verified_model_use as CatalogRow | undefined;
  const organizations = Array.isArray(timelineRoot.organizations) ? (timelineRoot.organizations as string[]) : [];
  return (
    <div className="timeline-view">
      <div className="timeline-summary">
        <div>
          <strong>{asString(timelineRoot.component) ?? report.title}</strong>
          <span>{asString(timelineRoot.type) ?? "component"}</span>
        </div>
        <div>
          <strong>{organizations.length}</strong>
          <span>labs</span>
        </div>
        <div>
          <strong>{timeline.length}</strong>
          <span>years</span>
        </div>
      </div>
      {firstUse && (
        <div className="first-use">
          <strong>First verified model use</strong>
          <p>
            {asString(firstUse.model)} by {asString(firstUse.org)} in {asNumber(firstUse.year) ?? "?"}
          </p>
          <SourceButton url={asString(firstUse.source_url) ?? ""} label="Open proof" />
        </div>
      )}
      <div className="timeline-list">
        {timeline.map((row) => {
          const year = asNumber(row.year) ?? 0;
          const modelList = Array.isArray(row.models) ? row.models.map(String) : [];
          const orgList = Array.isArray(row.orgs) ? row.orgs.map(String) : [];
          return (
            <div key={year}>
              <strong>{year}</strong>
              <span>{modelList.join(", ")}</span>
              <small>{orgList.join(", ")}</small>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function asRows(value: unknown): CatalogRow[] {
  return Array.isArray(value) ? (value.filter((item) => item && typeof item === "object") as CatalogRow[]) : [];
}

function asStringArray(value: unknown): string[] {
  return Array.isArray(value) ? value.map(String) : [];
}

function collectProvenanceRows(value: unknown): CatalogRow[] {
  if (Array.isArray(value)) {
    return value.flatMap((item) => collectProvenanceRows(item));
  }
  if (!value || typeof value !== "object") {
    return [];
  }
  const row = value as CatalogRow;
  const hasProvenance =
    Boolean(asString(row.source_url)) ||
    Boolean(asString(row.source)) ||
    Boolean(asString(row.quote)) ||
    Boolean(asString(row.verified_by)) ||
    Boolean(asString(row.arxiv_id)) ||
    Boolean(asString(row.benchmark));
  const nested = Object.values(row)
    .filter((item) => Array.isArray(item))
    .flatMap((item) => collectProvenanceRows(item));
  return hasProvenance ? [row, ...nested] : nested;
}

function ProvenancePanel({ report }: { report: AtlasReport }) {
  const rows = collectProvenanceRows(report.evidence).slice(0, 8);
  if (rows.length === 0) {
    return null;
  }
  return (
    <div className="provenance-panel">
      <div>
        <strong>Sources / Provenance</strong>
        <span>Primary URLs, sections, quotes, and benchmark protocol fields</span>
      </div>
      <div className="provenance-grid">
        {rows.map((row, index) => {
          const arxivId = asString(row.arxiv_id);
          const sourceUrl = asString(row.source_url) ?? (arxivId ? `https://arxiv.org/abs/${arxivId}` : "");
          const title =
            asString(row.model) ??
            asString(row.component) ??
            asString(row.benchmark) ??
            asString(row.name) ??
            asString(row.uid) ??
            "Evidence row";
          const protocol = [
            asString(row.benchmark),
            row.shots !== undefined ? `${String(row.shots)}-shot` : "",
            asString(row.harness),
            asString(row.provenance_confidence) ? `${asString(row.provenance_confidence)} confidence` : "",
          ].filter(Boolean);
          return (
            <article key={`${title}-${sourceUrl || index}`}>
              <div>
                <strong>{title}</strong>
                {sourceUrl && <SourceButton url={sourceUrl} label={externalLabel(sourceUrl)} />}
              </div>
              {protocol.length > 0 && <p>{protocol.join(" · ")}</p>}
              {(asString(row.section) || asString(row.verified_by) || asString(row.source)) && (
                <small>
                  {[asString(row.section), asString(row.verified_by), asString(row.source)].filter(Boolean).join(" · ")}
                </small>
              )}
              {asString(row.quote) && <blockquote>{asString(row.quote)}</blockquote>}
              {asStringArray(row.risk_flags).length > 0 && (
                <ul className="dense-list">
                  {asStringArray(row.risk_flags).map((flag) => (
                    <li key={flag}>{flag}</li>
                  ))}
                </ul>
              )}
            </article>
          );
        })}
      </div>
    </div>
  );
}

function ReportCard({ report }: { report: AtlasReport }) {
  const sourceLinks = report.evidence
    .map((row) => {
      const url = asString(row.source_url);
      const label = asString(row.model) ?? asString(row.component) ?? asString(row.name) ?? asString(row.uid);
      return url ? { url, label: label ?? externalLabel(url) } : null;
    })
    .filter(Boolean)
    .slice(0, 8) as { url: string; label: string }[];

  return (
    <article className="Box report-card">
      <div className="report-header">
        <h3>{report.title}</h3>
        <span className="Label Label--accent">{report.report_id}</span>
      </div>
      <p className="answer">{report.answer}</p>

      {report.caveats.length > 0 && (
        <div className="flash flash-warn">
          <strong>Caveats</strong>
          <ul>
            {report.caveats.map((caveat) => (
              <li key={caveat}>{caveat}</li>
            ))}
          </ul>
        </div>
      )}

      {sourceLinks.length > 0 && (
        <div className="source-list">
          {sourceLinks.map((source) => (
            <SourceButton key={`${source.url}-${source.label}`} url={source.url} label={source.label} />
          ))}
        </div>
      )}

      {report.report_id === "component-timeline" && <ComponentTimelineView report={report} />}

      <ProvenancePanel report={report} />

      <details>
        <summary>Evidence JSON</summary>
        <JsonBlock value={report.evidence} />
      </details>
    </article>
  );
}

function ConnectionBanner({
  status,
  error,
}: {
  status: "checking" | "online" | "offline";
  error: string | null;
}) {
  if (status === "online") {
    return (
      <div className="flash flash-success">
        Connected to Atlas at <code>{getResolvedApiBaseUrl()}</code>
      </div>
    );
  }
  if (status === "checking") {
    return <div className="flash">Checking Atlas backend at {configuredApiBaseUrl}...</div>;
  }
  return (
    <div className="flash flash-warn">
      <strong>Offline demo mode.</strong>
      <p>
        The UI is using a bundled judge-safe demo snapshot. For live data, start Atlas
        from the repo root, then refresh this page:
        <code>python scripts/atlas.py serve --host 127.0.0.1 --port 8765</code>
      </p>
      <p>
        Browser check:
        <a href="http://127.0.0.1:8765/health" target="_blank" rel="noreferrer">
          http://127.0.0.1:8765/health
        </a>
      </p>
      {error && <small>{error}</small>}
    </div>
  );
}

const BRANCH_COLORS = ["#58a6ff", "#3fb950", "#d29922", "#bc8cff", "#f85149", "#39c5cf"];

function groupModelsByLab(models: ModelRow[]): { lab: string; models: ModelRow[] }[] {
  const groups = new Map<string, ModelRow[]>();
  models.forEach((row) => {
    const lab = row.org || "Unknown";
    groups.set(lab, [...(groups.get(lab) ?? []), row]);
  });
  return Array.from(groups, ([lab, rows]) => ({
    lab,
    models: rows.sort((a, b) => a.name.localeCompare(b.name) || a.year - b.year),
  })).sort((a, b) => a.lab.localeCompare(b.lab));
}

function MethodList({
  rows,
  onEvidence,
  onTimeline,
}: {
  rows: EvidenceRow[];
  selectedModel: string;
  onEvidence: (row: EvidenceRow) => void;
  onTimeline: (row: EvidenceRow) => void;
}) {
  if (rows.length === 0) {
    return <p className="empty-state">No verified claims in this bucket yet.</p>;
  }

  return (
    <div className="method-list">
      {rows.map((row) => (
        <div key={`${row.model}-${row.component_uid}-${row.rel}-${row.source_url}`}>
          <span>
            <strong>{row.component}</strong>
            <small>
              {row.rel} · {row.component_uid}
            </small>
          </span>
          <span className="method-actions">
            <button type="button" onClick={() => onEvidence(row)}>
              Evidence
            </button>
            <button type="button" onClick={() => onTimeline(row)}>
              Timeline
            </button>
            <SourceButton url={row.source_url} label={externalLabel(row.source_url)} />
          </span>
        </div>
      ))}
    </div>
  );
}

function ModelDepthPanel({
  model,
  sharedMethods,
  specificMethods,
  onEvidence,
  onTimeline,
  onDiff,
  onCuration,
}: {
  model: ModelRow;
  sharedMethods: EvidenceRow[];
  specificMethods: EvidenceRow[];
  onEvidence: (row: EvidenceRow) => void;
  onTimeline: (row: EvidenceRow) => void;
  onDiff: () => void;
  onCuration: () => void;
}) {
  const status =
    model.n_claims === 0 ? "metadata only" : model.n_claims === 1 ? "single verified claim" : "multiple verified claims";
  return (
    <section className="Box">
      <div className="Box-header">
        <h2>Selected Model: {model.name}</h2>
        <span className={`Label ${model.n_claims > 1 ? "Label--success" : "Label--warn"}`}>{status}</span>
      </div>
      <div className="model-detail">
        <div>
          <strong>Lineage</strong>
          <p>
            {model.derives_from.length > 0
              ? model.derives_from.map((parent) => `${parent.parent} (${parent.reason})`).join(", ")
              : "Root or standalone model in the current seed graph."}
          </p>
        </div>
        <div>
          <strong>Scale</strong>
          <p>
            {model.params_active_B ?? model.params_total_B ?? "?"}B active params · {model.context_length ?? "?"} context ·{" "}
            {model.license}
          </p>
        </div>
        <div>
          <strong>Sources</strong>
          <SourceLinks model={model} />
        </div>
      </div>

      {model.n_claims === 0 ? (
        <div className="curation-callout">
          <strong>Metadata-only roadmap node</strong>
          <p>
            Atlas knows this model exists, but has not extracted verified architecture claims yet. Use the source links
            above to curate the official paper, HuggingFace card, or GitHub/config before presenting it as evidence.
          </p>
        </div>
      ) : (
        <div className="split-methods">
          <div>
            <h3>Shared Parts Used Here</h3>
            <MethodList rows={sharedMethods} selectedModel={model.name} onEvidence={onEvidence} onTimeline={onTimeline} />
          </div>
          <div>
            <h3>Model-Specific / Changed Parts</h3>
            <MethodList rows={specificMethods} selectedModel={model.name} onEvidence={onEvidence} onTimeline={onTimeline} />
          </div>
        </div>
      )}

      <div className="button-row model-actions">
        <button type="button" onClick={onDiff}>
          Open diff
        </button>
        {model.n_claims === 0 && (
          <button type="button" onClick={onCuration}>
            Find source leads
          </button>
        )}
      </div>
    </section>
  );
}

function BranchCommitGraph({
  models,
  selectedModel,
  onSelectModel,
}: {
  models: ModelRow[];
  selectedModel: string;
  onSelectModel: (model: ModelRow) => void;
}) {
  const labGroups = groupModelsByLab(models);
  return (
    <div className="commit-graph unified-tree" aria-label="Unified model lineage tree grouped by lab">
      {labGroups.map((group, groupIndex) => {
        const color = BRANCH_COLORS[groupIndex % BRANCH_COLORS.length];
        return (
          <section key={group.lab} className="lab-tree-section">
            <div className="lab-heading unified">
              <span className="branch-swatch" style={{ background: color }} />
              <strong>{group.lab}</strong>
              <span>{group.models.length} models</span>
            </div>
            <div className="commit-list">
              {group.models.map((row, rowIndex) => {
                const selected = row.name === selectedModel;
                const isFirst = rowIndex === 0;
                const isLast = rowIndex === group.models.length - 1;
                return (
                  <button
                    key={row.name}
                    className={`commit-row ${selected ? "selected" : ""}`}
                    type="button"
                    onClick={() => onSelectModel(row)}
                  >
                    <span className="commit-lanes" aria-hidden="true">
                      {!isFirst && <span className="lane lane-above" style={{ background: color }} />}
                      <span className="commit-dot" style={{ borderColor: color, background: selected ? color : "#0d1117" }} />
                      {!isLast && <span className="lane lane-below" style={{ background: color }} />}
                      {row.derives_from.length > 0 && <span className="merge-lane" />}
                    </span>
                    <span className="commit-main">
                      <strong>{row.name}</strong>
                      <span>
                        {row.year} · {row.architecture} · {row.has_claims ? `${row.n_claims} claims` : "metadata only"}
                      </span>
                      {row.derives_from.length > 0 && (
                        <span className="parent-list">
                          from {row.derives_from.map((parent) => parent.parent).join(", ")}
                        </span>
                      )}
                    </span>
                  </button>
                );
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
}

function TrustBadge({ status }: { status: "verified" | "needs-review" | "discovery" | "benchmark-risk" | "low-confidence" }) {
  const labels = {
    verified: "Verified",
    "needs-review": "Needs review",
    discovery: "Source discovery only",
    "benchmark-risk": "Benchmark protocol risky",
    "low-confidence": "Low confidence",
  };
  const classes = {
    verified: "Label--success",
    "needs-review": "Label--warn",
    discovery: "Label--accent",
    "benchmark-risk": "Label--warn",
    "low-confidence": "Label--danger",
  };
  return <span className={`Label ${classes[status]}`}>{labels[status]}</span>;
}

function relationSymbol(rel: string): string {
  if (rel === "INTRODUCES") return "+";
  if (rel === "MODIFIES") return "~";
  if (rel === "REMOVES") return "-";
  return "=";
}

function ModelCommitPage({
  model,
  evidenceRows,
  onEvidence,
}: {
  model: ModelRow;
  evidenceRows: EvidenceRow[];
  onEvidence: (row: EvidenceRow) => void;
}) {
  const parent = model.derives_from[0]?.parent ?? "Root / unknown parent";
  const changedRows = evidenceRows.filter((row) => row.rel !== "REUSES");
  const filesChanged = changedRows.length > 0 ? changedRows : evidenceRows.slice(0, 5);
  return (
    <section className="Box commit-page">
      <div className="Box-header">
        <h2>{model.name}</h2>
        <TrustBadge status={model.n_claims > 0 ? "verified" : "needs-review"} />
      </div>
      <div className="commit-meta">
        <div>
          <span>Commit date</span>
          <strong>{model.year}</strong>
        </div>
        <div>
          <span>Parent</span>
          <strong>{parent}</strong>
        </div>
        <div>
          <span>Evidence</span>
          <strong>{model.n_claims} claims</strong>
        </div>
      </div>
      <div className="changed-files">
        <h3>Files changed</h3>
        {filesChanged.length === 0 ? (
          <p className="empty-state">No verified architecture claims yet. This model is a roadmap node.</p>
        ) : (
          filesChanged.map((row) => (
            <button key={`${row.component_uid}-${row.rel}-${row.source_url}`} type="button" onClick={() => onEvidence(row)}>
              <code className={`diff-symbol diff-${relationSymbol(row.rel)}`}>{relationSymbol(row.rel)}</code>
              <span>
                <strong>{row.component}</strong>
                <small>{row.rel} · {row.section || row.arxiv_id || "source-backed claim"}</small>
              </span>
            </button>
          ))
        )}
      </div>
      <div className="commit-evidence">
        <h3>Evidence</h3>
        {evidenceRows.slice(0, 3).map((row) => (
          <blockquote key={`${row.component_uid}-${row.quote || row.source_url}`}>
            {row.quote || `${row.rel} ${row.component}`}
            <footer>
              {row.section || row.verified_by || "verified source"} <SourceButton url={row.source_url} label="Open source" />
            </footer>
          </blockquote>
        ))}
      </div>
    </section>
  );
}

function ClaimContributionForm({
  claimDraft,
  onChange,
  modelNames,
  components,
  taxonomy,
}: {
  claimDraft: Record<string, string>;
  onChange: (field: string, value: string) => void;
  modelNames: string[];
  components: ComponentRow[];
  taxonomy: { rel: string[]; verified_by: string[] } | null;
}) {
  const relOptions = taxonomy?.rel ?? ["INTRODUCES", "REUSES", "MODIFIES", "REMOVES"];
  const verifiedByOptions =
    taxonomy?.verified_by ?? [
      "ar5iv HTML",
      "PDF direct download verified",
      "official HuggingFace model card",
      "official HuggingFace config",
      "official GitHub repository",
      "official lab blog post",
    ];
  return (
    <section className="Box claim-flow">
      <div className="Box-header">
        <h2>Claim PR</h2>
        <span className="muted">Model {"->"} Component {"->"} Relation {"->"} Source {"->"} Section {"->"} Quote</span>
      </div>
      <p className="muted" style={{ margin: "0 1rem" }}>
        This generates a PR-ready JSON file preview under <code>contrib/claims/</code>. CI validates it before anything is merged.
      </p>
      <div className="claim-steps">
        <label>
          Model
          <input
            list="claim-model-options"
            placeholder="LLaMA-3"
            value={claimDraft.model ?? ""}
            onChange={(event) => onChange("model", event.target.value)}
          />
        </label>
        <datalist id="claim-model-options">
          {modelNames.map((name) => (
            <option key={name} value={name} />
          ))}
        </datalist>
        <label>
          Component UID
          <select value={claimDraft.component_uid ?? ""} onChange={(event) => onChange("component_uid", event.target.value)}>
            <option value="">Select component UID</option>
            {components
              .slice()
              .sort((a, b) => a.uid.localeCompare(b.uid))
              .map((component) => (
                <option key={component.uid} value={component.uid}>
                  {component.uid} — {component.name}
                </option>
              ))}
          </select>
        </label>
        <label>
          Relation
          <select value={claimDraft.rel ?? ""} onChange={(event) => onChange("rel", event.target.value)}>
            {relOptions.map((rel) => (
              <option key={rel} value={rel}>
                {rel}
              </option>
            ))}
          </select>
        </label>
        <label>
          arXiv ID
          <input placeholder="2407.21783" value={claimDraft.arxiv_id ?? ""} onChange={(event) => onChange("arxiv_id", event.target.value)} />
        </label>
        <label>
          Section
          <input placeholder="§3.1" value={claimDraft.section ?? ""} onChange={(event) => onChange("section", event.target.value)} />
        </label>
        <label>
          Quote (verbatim)
          <input placeholder="We increase the RoPE base frequency..." value={claimDraft.quote ?? ""} onChange={(event) => onChange("quote", event.target.value)} />
        </label>
        <label>
          Verified by
          <select value={claimDraft.verified_by ?? ""} onChange={(event) => onChange("verified_by", event.target.value)}>
            {verifiedByOptions.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="claim-preview">
        <div>
          <strong>Review contract</strong>
          <p>No quote, no claim. Discovery packets can suggest sources, but cannot write facts directly.</p>
          <div className="trust-row">
            <TrustBadge status="needs-review" />
            <TrustBadge status="discovery" />
            <TrustBadge status="verified" />
          </div>
        </div>
        <JsonBlock
          value={{
            model: claimDraft.model || "LLaMA-3",
            component_uid: claimDraft.component_uid || "rope",
            rel: claimDraft.rel || "MODIFIES",
            arxiv_id: claimDraft.arxiv_id || "2407.21783",
            section: claimDraft.section || "§3.1",
            quote: claimDraft.quote || "We increase the RoPE base frequency...",
            verified_by: claimDraft.verified_by || "ar5iv HTML",
            status: "needs_review",
          }}
        />
      </div>
    </section>
  );
}

const ROADMAP_ITEMS = [
  {
    model: "Nemotron-H",
    why: "Hybrid architecture branch from a major independent lab.",
    sources: "Primary paper and official model card available.",
    needed: "Attention, hybrid block, tokenizer, training objective claims.",
    difficulty: "Medium",
  },
  {
    model: "Qwen3 variants",
    why: "High-impact open family with dense and MoE releases.",
    sources: "Model cards, technical report, GitHub configs.",
    needed: "MoE, reasoning mode, tokenizer, context-length claims.",
    difficulty: "Medium",
  },
  {
    model: "QwQ-32B",
    why: "Reasoning-focused open release useful for benchmark caveat work.",
    sources: "Official model card and release notes.",
    needed: "Reasoning/training objective claims and benchmark protocol notes.",
    difficulty: "Low",
  },
  {
    model: "DeepSeek-R1-0528",
    why: "Important update in the DeepSeek reasoning lineage.",
    sources: "Official release notes and model card leads.",
    needed: "Delta from R1, benchmark caveats, source quotes.",
    difficulty: "Medium",
  },
  {
    model: "Llama-3.1-Nemotron",
    why: "Derivative lineage helps test the model-release-as-commit metaphor.",
    sources: "NVIDIA/Red Hat model cards and source packets.",
    needed: "Parentage, distillation/alignment claims, serving caveats.",
    difficulty: "Low",
  },
];

function RoadmapQueue({
  onContribute,
  onSources,
}: {
  onContribute: (item: (typeof ROADMAP_ITEMS)[number]) => void;
  onSources: (item: (typeof ROADMAP_ITEMS)[number]) => void;
}) {
  return (
    <section className="Box roadmap">
      <div className="Box-header">
        <h2>Public Roadmap / Bounty Queue</h2>
        <span className="muted">High-priority missing or under-curated releases</span>
      </div>
      <div className="roadmap-grid">
        {ROADMAP_ITEMS.map((item) => (
          <article key={item.model}>
            <div>
              <strong>{item.model}</strong>
              <span>{item.difficulty}</span>
            </div>
            <p>{item.why}</p>
            <dl>
              <dt>Available sources</dt>
              <dd>{item.sources}</dd>
              <dt>Needed claims</dt>
              <dd>{item.needed}</dd>
            </dl>
            <div className="button-row">
              <button type="button" onClick={() => onContribute(item)}>
                Contribute claim
              </button>
              <button type="button" onClick={() => onSources(item)}>
                Find sources
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

export default function App() {
  const [connection, setConnection] = useState<"checking" | "online" | "offline">("checking");
  const [error, setError] = useState<string | null>(null);
  const [bundle, setBundle] = useState<DemoBundle | null>(null);
  const [activeReport, setActiveReport] = useState<AtlasReport | null>(null);
  const [models, setModels] = useState<ModelRow[]>([]);
  const [components, setComponents] = useState<ComponentRow[]>([]);
  const [evidence, setEvidence] = useState<EvidenceRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<TabId>("code");
  const [model, setModel] = useState("LLaMA-3");
  const [component, setComponent] = useState("rope");
  const [packet, setPacket] = useState("deepseek-coder-v2");
  const [catalogQuery, setCatalogQuery] = useState("");
  const [askPrompt, setAskPrompt] = useState("What changed from LLaMA-2 to LLaMA-3?");
  const [claimPreview, setClaimPreview] = useState<AtlasReport | null>(null);
  const [claimPreviewStatus, setClaimPreviewStatus] = useState<string | null>(null);
  const [taxonomy, setTaxonomy] = useState<{ rel: string[]; verified_by: string[] } | null>(null);
  const [claimQueue, setClaimQueue] = useState<AtlasReport | null>(null);
  const [claimDraft, setClaimDraft] = useState<Record<string, string>>({
    model: "LLaMA-3",
    component_uid: "rope",
    rel: "MODIFIES",
    arxiv_id: "2407.21783",
    section: "3.1",
    quote: "We increase the RoPE base frequency...",
    verified_by: "ar5iv HTML",
  });

  useEffect(() => {
    let cancelled = false;

    async function bootDemo() {
      let healthError: string | null = null;
      try {
        await getHealth();
      } catch (err) {
        healthError = err instanceof Error ? err.message : String(err);
      }

      try {
        const [demo, modelReport, componentReport, evidenceReport] = await Promise.all([
          getDemoBundle(),
          getReport("/models?limit=1000"),
          getReport("/components?limit=1000"),
          getReport("/evidence?limit=5000"),
        ]);
        if (cancelled) {
          return;
        }
        setBundle(demo);
        setActiveReport(demo.reports[0] ?? null);
        setModels(modelReport.evidence.map(toModelRow).filter(Boolean) as ModelRow[]);
        setComponents(componentReport.evidence.map(toComponentRow).filter(Boolean) as ComponentRow[]);
        setEvidence(evidenceReport.evidence.map(toEvidenceRow).filter(Boolean) as EvidenceRow[]);
        try {
          const tax = await getReport("/taxonomy");
          const root = tax.evidence[0] as Record<string, unknown> | undefined;
          const rel = Array.isArray(root?.rel) ? (root?.rel as string[]) : [];
          const verified_by = Array.isArray(root?.verified_by) ? (root?.verified_by as string[]) : [];
          setTaxonomy(rel.length > 0 && verified_by.length > 0 ? { rel, verified_by } : null);
        } catch {
          setTaxonomy(null);
        }
        setConnection(healthError || !hasLiveApiConnection() ? "offline" : "online");
        setError(healthError);
      } catch (err) {
        if (cancelled) {
          return;
        }
        setConnection("offline");
        setError(err instanceof Error ? err.message : String(err));
      }
    }

    bootDemo();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (activeTab !== "issues" || claimQueue) {
      return;
    }
    let cancelled = false;
    getReport("/claims/queue")
      .then((report) => {
        if (!cancelled) {
          setClaimQueue(report);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setClaimQueue(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [activeTab, claimQueue]);

  async function refreshClaimQueue() {
    setLoading(true);
    try {
      const report = await getReport("/claims/queue");
      setClaimQueue(report);
    } finally {
      setLoading(false);
    }
  }

  function navigateToTab(tab: TabId) {
    setActiveTab(tab);
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (tab === "insights") {
      void loadReport("/core");
    }
    if (tab === "issues") {
      void refreshClaimQueue();
      void loadReport("/claims/queue");
    }
    if (tab === "actions") {
      void loadReport("/sources");
    }
    if (tab === "api") {
      void loadReport("/models?claimed_only=true&limit=20");
    }
  }

  const modelPath = useMemo(() => `/diff?model=${encodeParam(model)}`, [model]);

  async function loadReport(path: string) {
    setLoading(true);
    setError(null);
    try {
      const report = await getReport(path);
      setActiveReport(report);
      if (hasLiveApiConnection()) {
        setConnection("online");
      }
    } catch (err) {
      setConnection("offline");
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  async function loadDemoFlow() {
    setLoading(true);
    setError(null);
    try {
      const demo = await getDemoBundle();
      setBundle(demo);
      setActiveReport(demo.reports[0] ?? null);
      setActiveTab("code");
      window.scrollTo({ top: 0, behavior: "smooth" });
      if (hasLiveApiConnection()) {
        setConnection("online");
      }
    } catch (err) {
      setConnection("offline");
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  const modelNames = models.map((row) => row.name);
  const componentUids = components.map((row) => row.uid);
  const selectedModel = models.find((row) => row.name === model) ?? models[0] ?? null;
  const modelEvidence = evidence.filter((row) => row.model === selectedModel?.name);
  const selectedMethods = Array.from(
    new Map(modelEvidence.map((row) => [`${row.component_uid}-${row.rel}-${row.source_url}`, row])).values(),
  );
  const componentByUid = new Map(components.map((row) => [row.uid, row]));
  const metadataOnlyModels = models.filter((row) => row.n_claims === 0);
  const singleClaimModels = models.filter((row) => row.n_claims === 1);
  const multiClaimModels = models.filter((row) => row.n_claims > 1);
  const globallySharedComponents = components
    .filter((row) => row.n_orgs >= 8 && !row.removed)
    .sort((a, b) => b.n_orgs - a.n_orgs || b.n_models - a.n_models || a.name.localeCompare(b.name));
  const selectedSharedMethods = selectedMethods.filter(
    (row) => (componentByUid.get(row.component_uid)?.n_orgs ?? 0) >= 8,
  );
  const selectedSpecificMethods = selectedMethods.filter(
    (row) => row.rel !== "REUSES" || (componentByUid.get(row.component_uid)?.n_orgs ?? 0) < 8,
  );
  const filteredModels = models.filter((row) => {
    const query = catalogQuery.trim().toLowerCase();
    if (!query) {
      return true;
    }
    return [row.name, row.org, row.architecture, row.license].some((value) =>
      value.toLowerCase().includes(query),
    );
  });
  const filteredComponents = components.filter((row) => {
    const query = catalogQuery.trim().toLowerCase();
    if (!query) {
      return true;
    }
    return [row.uid, row.name, row.type, row.description].some((value) =>
      value.toLowerCase().includes(query),
    );
  });
  const labGroups = groupModelsByLab(filteredModels);

  function openReport(path: string, tab: TabId = activeTab) {
    setActiveTab(tab);
    void loadReport(path);
  }

  function selectModel(row: ModelRow, tab: TabId = activeTab) {
    setModel(row.name);
    openReport(`/diff?model=${encodeParam(row.name)}`, tab);
  }

  function openEvidenceFor(modelName: string, componentUid: string, tab: TabId = activeTab) {
    setModel(modelName);
    setComponent(componentUid);
    openReport(
      `/evidence?model=${encodeParam(modelName)}&component=${encodeParam(componentUid)}&limit=50`,
      tab,
    );
  }

  function askAtlas() {
    const prompt = askPrompt.toLowerCase();
    if (prompt.includes("rope") && (prompt.includes("spread") || prompt.includes("timeline"))) {
      openReport("/component?uid=rope", "code");
      return;
    }
    if (prompt.includes("benchmark") || prompt.includes("caveat")) {
      openReport("/benchmark-risk", "code");
      return;
    }
    if (prompt.includes("deepseek") && prompt.includes("novel")) {
      openReport("/novelty?model=DeepSeek-V3", "code");
      return;
    }
    openReport("/compare?base=LLaMA-2&target=LLaMA-3", "code");
  }

  function claimPreviewRoot(): Record<string, unknown> | undefined {
    return claimPreview?.evidence[0] as Record<string, unknown> | undefined;
  }

  async function copyClaimFileJson() {
    const fileContent = asString(claimPreviewRoot()?.file_content) ?? "";
    if (!fileContent) {
      setClaimPreviewStatus("Generate a preview first.");
      return;
    }
    try {
      await navigator.clipboard.writeText(fileContent);
      setClaimPreviewStatus("Copied claim JSON.");
    } catch {
      setClaimPreviewStatus("Clipboard blocked. Use Download JSON or copy from the preview.");
    }
  }

  function downloadClaimFileJson() {
    const root = claimPreviewRoot();
    const fileContent = asString(root?.file_content) ?? "";
    const suggestedPath = asString(root?.suggested_path) ?? "contrib/claims/claim.json";
    if (!fileContent) {
      setClaimPreviewStatus("Generate a preview first.");
      return;
    }
    const filename = suggestedPath.split("/").pop() ?? "claim.json";
    const url = URL.createObjectURL(new Blob([fileContent], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    setClaimPreviewStatus(`Downloaded ${filename}.`);
  }

  function renderTabContent() {
    if (activeTab === "issues") {
      return (
        <>
          <section className="Box">
            <div className="Box-header">
              <h2>Review Queue</h2>
              <span className="muted">Self-auditing graph status</span>
            </div>
            <div className="button-row" style={{ padding: "0 1rem 1rem" }}>
              <button disabled={loading} type="button" onClick={() => void refreshClaimQueue()}>
                Refresh claim queue
              </button>
              <button disabled={loading} type="button" onClick={() => loadReport("/claims/queue")}>
                Open as report
              </button>
            </div>
            {claimQueue && (
              <div className="roadmap-grid" style={{ paddingTop: 0 }}>
                {asRows((claimQueue.evidence[0] as Record<string, unknown> | undefined)?.items).length === 0 ? (
                  <article>
                    <strong>No pending claim files yet</strong>
                    <p>Add a file under <code>contrib/claims/</code> in a PR, then it will show up here.</p>
                  </article>
                ) : (
                  asRows((claimQueue.evidence[0] as Record<string, unknown> | undefined)?.items).map((item) => (
                    <article key={asString(item.path) ?? Math.random().toString(16)}>
                      <div>
                        <strong>{asString(item.path) ?? "claim file"}</strong>
                        <span>{asString(item.ok) === "true" || item.ok === true ? "OK" : "Needs fixes"}</span>
                      </div>
                      <p>
                        {asString(item.model) ?? ""} · {asString(item.rel) ?? ""} · {asString(item.component_uid) ?? ""}
                      </p>
                      {asStringArray(item.errors).length > 0 ? (
                        <ul className="dense-list">
                          {asStringArray(item.errors).map((err) => (
                            <li key={err}>{err}</li>
                          ))}
                        </ul>
                      ) : (
                        <TrustBadge status="verified" />
                      )}
                      {asStringArray(item.warnings).length > 0 && (
                        <ul className="dense-list">
                          {asStringArray(item.warnings).map((warning) => (
                            <li key={warning}>{warning}</li>
                          ))}
                        </ul>
                      )}
                    </article>
                  ))
                )}
              </div>
            )}
            <div className="trust-grid">
              <article>
                <TrustBadge status="verified" />
                <strong>Quote-backed claims</strong>
                <p>{models.filter((row) => row.has_claims).length} models have verified evidence rows.</p>
              </article>
              <article>
                <TrustBadge status="needs-review" />
                <strong>Metadata-only roadmap nodes</strong>
                <p>{metadataOnlyModels.length} models are known releases but need claim extraction.</p>
              </article>
              <article>
                <TrustBadge status="benchmark-risk" />
                <strong>Benchmark caveats</strong>
                <p>Mixed harnesses, shot counts, and reporting protocols are separated from architecture claims.</p>
              </article>
            </div>
            <div className="file-list">
              <button className="file-row" type="button" onClick={() => loadReport("/benchmark-risk")}>
                <span className="file-icon">●</span>
                <span>Benchmark protocol mismatches</span>
                <code>/benchmark-risk</code>
              </button>
              <button className="file-row" type="button" onClick={() => loadReport("/core")}>
                <span className="file-icon">●</span>
                <span>Strict invariant-core caveats</span>
                <code>/core</code>
              </button>
            </div>
          </section>
          {activeReport && <ReportCard report={activeReport} />}
        </>
      );
    }

    if (activeTab === "pulls") {
      return (
        <>
          <ClaimContributionForm
            claimDraft={claimDraft}
            onChange={(field, value) => setClaimDraft((current) => ({ ...current, [field]: value }))}
            modelNames={modelNames}
            components={components}
            taxonomy={taxonomy}
          />
          <section className="Box">
            <div className="Box-header">
              <h2>Preview & Validate</h2>
              <span className="muted">Generates a PR-ready contrib/claims file</span>
            </div>
            <div className="button-row" style={{ padding: "1rem" }}>
              <button
                disabled={loading}
                type="button"
                onClick={async () => {
                  setLoading(true);
                  try {
                    const report = await previewClaim({
                      model: claimDraft.model,
                      component_uid: claimDraft.component_uid,
                      rel: claimDraft.rel,
                      arxiv_id: claimDraft.arxiv_id,
                      section: claimDraft.section || "§3.1",
                      quote: claimDraft.quote,
                      verified_by: claimDraft.verified_by,
                    });
                    setClaimPreview(report);
                    const root = report.evidence[0] as Record<string, unknown> | undefined;
                    const errors = asStringArray(root?.errors);
                    setClaimPreviewStatus(errors.length === 0 ? "Preview ready. Copy or download the JSON." : "Preview generated with blocking errors.");
                  } finally {
                    setLoading(false);
                  }
                }}
              >
                Generate claim file preview
              </button>
              <button
                disabled={!claimPreview}
                type="button"
                onClick={() => void copyClaimFileJson()}
              >
                Copy claim file JSON
              </button>
              <button disabled={!claimPreview} type="button" onClick={downloadClaimFileJson}>
                Download JSON
              </button>
              <button
                disabled={loading}
                type="button"
                onClick={() => {
                  setClaimPreview(null);
                  setClaimPreviewStatus(null);
                }}
              >
                Clear
              </button>
            </div>
            {claimPreviewStatus && <div className="flash flash-compact">{claimPreviewStatus}</div>}
            {claimPreview && (
              <>
                <div className="claim-result">
                  {(() => {
                    const root = claimPreviewRoot();
                    const errors = asStringArray(root?.errors);
                    const warnings = asStringArray(root?.warnings);
                    const suggestedPath = asString(root?.suggested_path) ?? "contrib/claims/<generated>.json";
                    const contribution = (root?.contribution as Record<string, unknown> | undefined) ?? {};
                    return (
                      <>
                        <div>
                          <strong>{errors.length === 0 ? "Ready to add" : "Needs fixes"}</strong>
                          <TrustBadge status={errors.length === 0 ? "verified" : "needs-review"} />
                        </div>
                        <p>
                          Suggested file: <code>{suggestedPath}</code>
                        </p>
                        {errors.length > 0 && (
                          <ul className="dense-list">
                            {errors.map((error) => (
                              <li key={error}>{error}</li>
                            ))}
                          </ul>
                        )}
                        {warnings.length > 0 && (
                          <ul className="dense-list">
                            {warnings.map((warning) => (
                              <li key={warning}>{warning}</li>
                            ))}
                          </ul>
                        )}
                        {Object.keys(contribution).length > 0 && <JsonBlock value={contribution} />}
                      </>
                    );
                  })()}
                </div>
                <ReportCard report={claimPreview} />
              </>
            )}
          </section>
          <section className="Box">
            <div className="Box-header">
              <h2>Contribution Funnel</h2>
              <span className="muted">One verified fact at a time</span>
            </div>
            <div className="contribution-grid">
              <article>
                <strong>1. Discovery</strong>
                <p>Use packets, papers, model cards, and GitHub configs to find candidate sources.</p>
                <TrustBadge status="discovery" />
              </article>
              <article>
                <strong>2. Evidence contract</strong>
                <p>Claim needs source, section, exact quote, relation, and component vocabulary match.</p>
                <TrustBadge status="needs-review" />
              </article>
              <article>
                <strong>3. Mergeable claim</strong>
                <p>Validator and tests decide whether the graph can treat the fact as verified.</p>
                <TrustBadge status="verified" />
              </article>
            </div>
            <div className="file-list">
              <button className="file-row" type="button" onClick={() => loadReport("/sources")}>
                <span className="file-icon">⇄</span>
                <span>All source packets</span>
                <code>/sources</code>
              </button>
              <button
                className="file-row"
                type="button"
                onClick={() => loadReport(`/curation-prompt?packet=${encodeParam(packet)}`)}
              >
                <span className="file-icon">⇄</span>
                <span>Curation prompt for {packet}</span>
                <code>/curation-prompt</code>
              </button>
            </div>
          </section>
          {activeReport && <ReportCard report={activeReport} />}
        </>
      );
    }

    if (activeTab === "actions") {
      return (
        <>
          <RoadmapQueue
            onContribute={(item) => {
              setClaimDraft((current) => ({
                ...current,
                model: item.model,
                quote: "",
                section: "",
              }));
              navigateToTab("pulls");
            }}
            onSources={(item) => {
              setPacket(item.model.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""));
              openReport("/sources", "actions");
            }}
          />
          <section className="Box">
            <div className="Box-header">
              <h2>Infrastructure API</h2>
              <span className="muted">Use KAIG as a research backend</span>
            </div>
            <div className="workflow-list">
              <div>
                <strong>Model catalog</strong>
                <code>GET /models?claimed_only=true</code>
                <button type="button" onClick={() => openReport("/models?claimed_only=true&limit=20", "actions")}>
                  Load catalog
                </button>
              </div>
              <div>
                <strong>Exact evidence</strong>
                <code>GET /evidence?model=LLaMA-3&component=rope</code>
                <button type="button" onClick={() => openEvidenceFor("LLaMA-3", "rope", "actions")}>
                  Load evidence
                </button>
              </div>
              <div>
                <strong>Component timeline</strong>
                <button type="button" onClick={() => loadReport("/component?uid=rope")}>
                  Load RoPE timeline
                </button>
              </div>
            </div>
          </section>
          {activeReport && <ReportCard report={activeReport} />}
        </>
      );
    }

    if (activeTab === "api") {
      const apiBase = getResolvedApiBaseUrl();
      const apiExamples = [
        {
          title: "Claim-backed model catalog",
          method: "GET",
          path: "/models?claimed_only=true&limit=20",
          action: () => openReport("/models?claimed_only=true&limit=20", "api"),
        },
        {
          title: "Exact evidence lookup",
          method: "GET",
          path: "/evidence?model=LLaMA-3&component=rope&limit=20",
          action: () => openEvidenceFor("LLaMA-3", "rope", "api"),
        },
        {
          title: "Component timeline",
          method: "GET",
          path: "/component?uid=rope",
          action: () => openReport("/component?uid=rope", "api"),
        },
        {
          title: "Claim PR queue",
          method: "GET",
          path: "/claims/queue",
          action: () => {
            void refreshClaimQueue();
            openReport("/claims/queue", "api");
          },
        },
        {
          title: "Contribution taxonomy",
          method: "GET",
          path: "/taxonomy",
          action: () => openReport("/taxonomy", "api"),
        },
      ];
      return (
        <>
          <section className="Box">
            <div className="Box-header">
              <h2>Atlas API</h2>
              <span className="muted">Backend endpoints used by the demo UI</span>
            </div>
            <div className="api-hero">
              <div>
                <strong>Base URL</strong>
                <code>{apiBase}</code>
              </div>
              <div className="button-row">
                <a className="source-button" href={`${apiBase}/openapi.json`} target="_blank" rel="noreferrer">
                  Open OpenAPI JSON
                </a>
                <a className="source-button" href={`${apiBase}/health`} target="_blank" rel="noreferrer">
                  Health check
                </a>
              </div>
            </div>
            <div className="workflow-list api-list">
              {apiExamples.map((example) => (
                <div key={example.path}>
                  <strong>{example.title}</strong>
                  <code>
                    {example.method} {example.path}
                  </code>
                  <button type="button" onClick={example.action}>
                    Run endpoint
                  </button>
                </div>
              ))}
            </div>
          </section>
          <section className="Box">
            <div className="Box-header">
              <h2>Contribution API</h2>
              <span className="muted">The frontend validates claims through this contract</span>
            </div>
            <div className="workflow-list api-list">
              <div>
                <strong>Preview a Claim PR file</strong>
                <code>POST /claim/preview</code>
                <button type="button" onClick={() => navigateToTab("pulls")}>
                  Open Contribute flow
                </button>
              </div>
              <div>
                <strong>Review pending claim files</strong>
                <code>GET /claims/queue</code>
                <button type="button" onClick={() => navigateToTab("issues")}>
                  Open Review queue
                </button>
              </div>
            </div>
          </section>
          {activeReport && <ReportCard report={activeReport} />}
        </>
      );
    }

    if (activeTab === "insights") {
      return (
        <>
          <section className="Box">
            <div className="Box-header">
              <h2>Lineage Tree</h2>
              <span className="muted">All model branches from Atlas</span>
            </div>
            <div className="graph-toolbar">
              <label>
                Filter graph
                <input
                  placeholder="model, org, architecture..."
                  value={catalogQuery}
                  onChange={(event) => setCatalogQuery(event.target.value)}
                />
              </label>
              <span className="muted">
                Showing {filteredModels.length} / {models.length} models
              </span>
            </div>
            <BranchCommitGraph
              models={filteredModels}
              selectedModel={selectedModel?.name ?? ""}
              onSelectModel={(row) => selectModel(row, "insights")}
            />
          </section>

          <section className="Box">
            <div className="Box-header">
              <h2>Atlas Coverage</h2>
              <span className="muted">Models, methods, and proof links</span>
            </div>
            <div className="insight-grid">
              <div>
                <strong>{models.length}</strong>
                <span>total models</span>
              </div>
              <div>
                <strong>{models.filter((row) => row.has_claims).length}</strong>
                <span>claim-backed models</span>
              </div>
              <div>
                <strong>{componentUids.length}</strong>
                <span>methods/components</span>
              </div>
            </div>
          </section>

          <section className="Box">
            <div className="Box-header">
              <h2>Globally Shared Core</h2>
              <span className="muted">Methods reused across many independent labs</span>
            </div>
            <div className="component-grid compact">
              {globallySharedComponents.map((row) => (
                <article key={row.uid} className="component-card">
                  <div>
                    <strong>{row.name}</strong>
                    <span>{row.n_orgs} labs · {row.n_models} models</span>
                  </div>
                  <p>{row.description}</p>
                  <div className="button-row">
                    <button
                      type="button"
                      onClick={() => {
                        setComponent(row.uid);
                        loadReport(`/component?uid=${encodeParam(row.uid)}`);
                      }}
                    >
                      Timeline
                    </button>
                    <SourceButton url={row.source_url} label={externalLabel(row.source_url)} />
                  </div>
                </article>
              ))}
            </div>
          </section>

          {selectedModel && (
            <ModelDepthPanel
              model={selectedModel}
              sharedMethods={selectedSharedMethods}
              specificMethods={selectedSpecificMethods}
              onEvidence={(row) => openEvidenceFor(selectedModel.name, row.component_uid, "insights")}
              onTimeline={(row) => loadReport(`/component?uid=${encodeParam(row.component_uid)}`)}
              onDiff={() => loadReport(`/diff?model=${encodeParam(selectedModel.name)}`)}
              onCuration={() => loadReport("/sources")}
            />
          )}

          {activeReport && <ReportCard report={activeReport} />}

          <section className="Box">
            <div className="Box-header">
              <h2>Methods</h2>
              <span className="muted">Click a method source to open its origin paper</span>
            </div>
            <div className="component-grid">
              {filteredComponents.map((row) => (
                <article key={row.uid} className="component-card">
                  <div>
                    <strong>{row.name}</strong>
                    <span>{row.type}</span>
                  </div>
                  <p>{row.description}</p>
                  <div className="button-row">
                    <button
                      type="button"
                      onClick={() => {
                        setComponent(row.uid);
                        loadReport(`/component?uid=${encodeParam(row.uid)}`);
                      }}
                    >
                      Timeline
                    </button>
                    <SourceButton url={row.source_url} label={externalLabel(row.source_url)} />
                  </div>
                </article>
              ))}
            </div>
          </section>
        </>
      );
    }

    return (
      <>
        <section className="Box atlas-hero">
          <div>
            <span className="Label Label--accent">Open evidence graph</span>
            <h1>KAIG Atlas</h1>
            <p>Git blame for open LLM architecture.</p>
            <p className="hero-subtitle">
              Every model release is a commit, every architecture change is a diff, and every claim links back to exact evidence.
            </p>
          </div>
          <div className="ask-box">
            <label>
              Ask a question
              <input value={askPrompt} onChange={(event) => setAskPrompt(event.target.value)} />
            </label>
            <button disabled={loading} type="button" onClick={askAtlas}>
              Ask Atlas
            </button>
          </div>
        </section>

        <section className="demo-cards">
          <button type="button" onClick={() => openReport("/compare?base=LLaMA-2&target=LLaMA-3", "code")}>
            <strong>Model Diff</strong>
            <span>LLaMA-2 {"->"} LLaMA-3</span>
          </button>
          <button type="button" onClick={() => openReport("/component?uid=rope", "code")}>
            <strong>Component Timeline</strong>
            <span>How RoPE spread</span>
          </button>
          <button type="button" onClick={() => openEvidenceFor("LLaMA-3", "rope", "code")}>
            <strong>Evidence Claim</strong>
            <span>Show the exact quote</span>
          </button>
        </section>

        {selectedModel && (
          <ModelCommitPage
            model={selectedModel}
            evidenceRows={modelEvidence}
            onEvidence={(row) => openEvidenceFor(selectedModel.name, row.component_uid, "code")}
          />
        )}

        <section id="reports" className="Box">
          <div className="Box-header">
            <h2>Askable Reports</h2>
            <span className="muted">Fast paths into the evidence graph</span>
          </div>
          <div className="file-list">
            {QUICK_ACTIONS.map((action) => (
              <button
                key={action.path}
                className="file-row"
                disabled={loading}
                type="button"
                onClick={() => loadReport(action.path)}
              >
                <span className="file-icon">▣</span>
                <span>{action.label}</span>
                <code>{action.path}</code>
              </button>
            ))}
          </div>
        </section>

        <section className="Box">
          <div className="Box-header">
            <h2>All Labs Branch List</h2>
            <span className="muted">GitHub-style model releases grouped by lab</span>
          </div>
          <div className="graph-toolbar">
            <label>
              Filter models
              <input
                placeholder="lab, model, architecture, license..."
                value={catalogQuery}
                onChange={(event) => setCatalogQuery(event.target.value)}
              />
            </label>
            <span className="muted">
              {labGroups.length} labs · {filteredModels.length} models
            </span>
          </div>
          <BranchCommitGraph
            models={filteredModels}
            selectedModel={selectedModel?.name ?? ""}
            onSelectModel={(row) => selectModel(row, "code")}
          />
        </section>

        <section className="Box">
          <div className="Box-header">
            <h2>Evidence Coverage</h2>
            <span className="muted">Metadata-only vs claim-backed models</span>
          </div>
          <div className="insight-grid">
            <div>
              <strong>{metadataOnlyModels.length}</strong>
              <span>metadata-only roadmap nodes</span>
            </div>
            <div>
              <strong>{singleClaimModels.length}</strong>
              <span>single-claim models</span>
            </div>
            <div>
              <strong>{multiClaimModels.length}</strong>
              <span>multiple-claim models</span>
            </div>
          </div>
        </section>

        <section className="Box">
          <div className="Box-header">
            <h2>Model Catalog</h2>
            <span className="muted">{models.length} models loaded</span>
          </div>
          <div className="catalog-toolbar">
            <input
              placeholder="Filter models or methods..."
              value={catalogQuery}
              onChange={(event) => setCatalogQuery(event.target.value)}
            />
            <button type="button" onClick={() => navigateToTab("insights")}>
              Open tree
            </button>
          </div>
          <div className="model-table">
            {labGroups.map((group) => (
              <section key={group.lab} className="model-lab-group">
                <h3>{group.lab}</h3>
                {group.models.map((row) => (
                  <div key={row.name} className={`model-row ${row.name === selectedModel?.name ? "selected" : ""}`}>
                    <button type="button" onClick={() => selectModel(row, "code")}>
                      <strong>{row.name}</strong>
                      <span>
                        {row.year} · {row.architecture} · {row.license}
                      </span>
                    </button>
                    <span>{row.has_claims ? `${row.n_claims} claims` : "metadata only"}</span>
                    <SourceLinks model={row} />
                  </div>
                ))}
              </section>
            ))}
          </div>
        </section>

        {selectedModel && (
          <ModelDepthPanel
            model={selectedModel}
            sharedMethods={selectedSharedMethods}
            specificMethods={selectedSpecificMethods}
            onEvidence={(row) => openEvidenceFor(selectedModel.name, row.component_uid, "code")}
            onTimeline={(row) => loadReport(`/component?uid=${encodeParam(row.component_uid)}`)}
            onDiff={() => loadReport(`/diff?model=${encodeParam(selectedModel.name)}`)}
            onCuration={() => loadReport("/sources")}
          />
        )}

        <section id="evidence" className="Box">
          <div className="Box-header">
            <h2>Targeted Evidence</h2>
            <span className="muted">Query exact proof paths</span>
          </div>
          <div className="form-grid">
            <label>
              Model
              <input
                list="model-options"
                value={model}
                onChange={(event) => setModel(event.target.value)}
              />
            </label>
            <label>
              Component UID
              <input
                list="component-options"
                value={component}
                onChange={(event) => setComponent(event.target.value)}
              />
            </label>
            <label>
              Source Packet
              <input value={packet} onChange={(event) => setPacket(event.target.value)} />
            </label>
          </div>
          <datalist id="model-options">
            {modelNames.map((name) => (
              <option key={name} value={name} />
            ))}
          </datalist>
          <datalist id="component-options">
            {componentUids.map((uid) => (
              <option key={uid} value={uid} />
            ))}
          </datalist>
          <div className="button-row">
            <button disabled={loading} type="button" onClick={() => loadReport(modelPath)}>
              Model Diff
            </button>
            <button disabled={loading} type="button" onClick={() => openEvidenceFor(model, component, "code")}>
              Evidence
            </button>
            <button
              disabled={loading}
              type="button"
              onClick={() => loadReport(`/sources?packet=${encodeParam(packet)}`)}
            >
              Packet
            </button>
          </div>
        </section>

        {activeReport && <ReportCard report={activeReport} />}

        {bundle && (
          <section id="bundle" className="Box">
            <div className="Box-header">
              <h2>Demo Bundle</h2>
              <span className="muted">One-click judge flow</span>
            </div>
            <p>{bundle.caveat}</p>
            <div className="report-list">
              {bundle.reports.map((report) => (
                <button
                  key={report.report_id}
                  className="report-pill"
                  type="button"
                  onClick={() => setActiveReport(report)}
                >
                  {report.title}
                </button>
              ))}
            </div>
          </section>
        )}
      </>
    );
  }

  return (
    <>
      <header className="Header">
        <div className="Header-item Header-item--brand">
          <span className="octicon">◆</span>
          <strong>KAIG Atlas</strong>
        </div>
        <nav className="Header-nav">
          <button type="button" onClick={() => navigateToTab("code")}>
            Ask
          </button>
          <button type="button" onClick={() => navigateToTab("insights")}>
            Explore
          </button>
          <button type="button" onClick={() => navigateToTab("pulls")}>
            Contribute
          </button>
          <button type="button" onClick={() => navigateToTab("issues")}>
            Review queue
          </button>
          <button type="button" onClick={() => navigateToTab("actions")}>
            Roadmap
          </button>
          <button type="button" onClick={loadDemoFlow}>
            Demo
          </button>
          <button type="button" onClick={() => navigateToTab("api")}>
            API
          </button>
        </nav>
      </header>

      <main className="page">
        <section className="repohead">
          <div>
            <div className="repo-title">
              <span className="repo-owner">open-models</span>
              <span>/</span>
              <strong>kaig-atlas</strong>
              <span className="Label">Public</span>
            </div>
            <p>Git blame for open LLM architecture: lineage, diffs, benchmark caveats, and quote-backed claims.</p>
          </div>
          <div className="repo-actions">
            <button type="button" onClick={() => navigateToTab("code")}>
              Ask a question
            </button>
            <button type="button" onClick={() => navigateToTab("pulls")}>
              Contribute evidence
            </button>
            <button type="button" onClick={() => navigateToTab("issues")}>
              Review queue
            </button>
            <button type="button" onClick={() => navigateToTab("actions")}>
              Roadmap
            </button>
          </div>
        </section>

        <nav className="tabs">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              className={activeTab === tab.id ? "selected" : ""}
              type="button"
              onClick={() => navigateToTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>

        <ConnectionBanner status={connection} error={error} />

        <div className="layout">
          <aside className="sidebar">
            <div className="Box">
              <h2>About</h2>
              <p>
                Git blame for model architecture: trace components, model diffs, and proof
                quotes.
              </p>
              <div className="topic-list">
                <span>LLM</span>
                <span>lineage</span>
                <span>evidence</span>
                <span>benchmarks</span>
              </div>
            </div>
            <div className="Box">
              <h2>Coverage contract</h2>
              <p>
                <strong>{models.filter((row) => row.has_claims).length} claim-backed models</strong>{" "}
                have quote-backed claims and benchmark provenance.
              </p>
              <p>
                <strong>{metadataOnlyModels.length} metadata-only models</strong>{" "}
                are roadmap nodes pending claim extraction.
              </p>
              <p>
                <strong>{components.length} components</strong> track the reusable architecture vocabulary.
              </p>
            </div>
            <div className="Box">
              <h2>Demo spine</h2>
              <p>
                This is the judge narration path: start with globally shared architecture, then drill into
                timelines, per-model diffs, novelty, benchmark risk, and source curation.
              </p>
              <div className="mini-list">
                {bundle?.reports.map((report) => (
                  <button
                    key={report.report_id}
                    type="button"
                    onClick={() => {
                      setActiveReport(report);
                      navigateToTab("code");
                    }}
                  >
                    {report.title}
                  </button>
                ))}
              </div>
            </div>
            <div className="Box">
              <h2>Labs</h2>
              <div className="mini-list">
                {groupModelsByLab(models).map((group) => (
                  <button
                    key={group.lab}
                    type="button"
                    onClick={() => {
                      setCatalogQuery(group.lab);
                      navigateToTab("insights");
                    }}
                  >
                    {group.lab} ({group.models.length})
                  </button>
                ))}
              </div>
            </div>
            <div className="Box">
              <h2>Components</h2>
              <div className="mini-list">
                {componentUids.map((uid) => (
                  <button
                    key={uid}
                    type="button"
                    onClick={() => {
                      setComponent(uid);
                      openReport(`/component?uid=${encodeParam(uid)}`, "insights");
                    }}
                  >
                    {uid}
                  </button>
                ))}
              </div>
            </div>
          </aside>

          <section className="content">
            {renderTabContent()}
          </section>
        </div>
      </main>
    </>
  );
}
