"""
KAIG Atlas backend layer.

This module turns the existing query and graph primitives into demo-ready,
evidence-backed reports. It deliberately does not mutate seed data.

Usage:
    python scripts/atlas.py ask "what is the convergent core?"
    python scripts/atlas.py ask "how novel is DeepSeek-V3?" --model DeepSeek-V3
    python scripts/atlas.py serve --host 127.0.0.1 --port 8765
"""

from __future__ import annotations

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

try:
    from scripts import query
except ImportError:  # pragma: no cover - supports `python scripts/atlas.py`
    import query  # type: ignore

from datetime import date


ROOT = Path(__file__).resolve().parent.parent
SEED_PATH = ROOT / "seed" / "seed.json"
PACKET_DIR = ROOT / "research_packets"
CLAIMS_DIR = ROOT / "contrib" / "claims"

ADOPTION_RELS = {"INTRODUCES", "REUSES", "MODIFIES"}
INNOVATION_RELS = {"INTRODUCES", "MODIFIES", "REMOVES"}

DEMO_QUESTIONS = [
    {
        "id": "convergent-core",
        "question": "Which LLM architecture components became the convergent core?",
    },
    {
        "id": "fastest-diffusion",
        "question": "Which architecture ideas spread fastest across labs?",
    },
    {
        "id": "model-diff",
        "question": "What changed in LLaMA-3 versus prior lineage?",
        "model": "LLaMA-3",
    },
    {
        "id": "novelty-score",
        "question": "Is DeepSeek-V3 architecturally novel or mostly recombined?",
        "model": "DeepSeek-V3",
    },
    {
        "id": "benchmark-risk",
        "question": "Which benchmark comparisons are risky because protocols differ?",
    },
    {
        "id": "component-timeline",
        "question": "How did RoPE spread across the open model ecosystem?",
        "component": "rope",
    },
    {
        "id": "pairwise-diff",
        "question": "What changed from LLaMA-2 to LLaMA-3?",
        "base": "LLaMA-2",
        "target": "LLaMA-3",
    },
    {
        "id": "source-discovery",
        "question": "Which curation source packets are ready for review?",
    },
]

OFFICIAL_SOURCE_CLASSES = {
    "official_github_repository",
    "official_huggingface_model_card",
    "official_huggingface_config",
    "official_lab_blog_post",
    "primary_paper_or_technical_report",
}


def load_data(path: Path = SEED_PATH) -> dict:
    return json.loads(path.read_text())


def load_source_packet(path: Path) -> dict:
    packet = json.loads(path.read_text())
    packet["_packet_name"] = path.name
    return packet


def load_source_packets(packet_dir: Path = PACKET_DIR) -> list[dict]:
    if not packet_dir.exists():
        return []
    return [load_source_packet(path) for path in sorted(packet_dir.glob("*.sources.json"))]


def truncate(value: str, limit: int = 220) -> str:
    value = " ".join(value.strip().split())
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."


def paper_index(data: dict) -> dict[str, dict]:
    return {paper["arxiv_id"]: paper for paper in data.get("papers", [])}


def fallback_source_url(source_id: str) -> str:
    if source_id.startswith(("http://", "https://")):
        return source_id
    if source_id and source_id[0].isdigit():
        return f"https://arxiv.org/abs/{source_id}"
    return ""


def source_url_for(source_id: str, papers: dict[str, dict]) -> str:
    paper = papers.get(source_id, {})
    return paper.get("url") or fallback_source_url(source_id)


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


ALLOWED_VERIFIED_BY = {
    "ar5iv HTML",
    "PDF direct download verified",
    "Meta blog — arxiv paper withdrawn",
    "arxiv abstract — paper withdrawn",
    "huggingface.co/tiiuae/falcon-180B model card",
    "huggingface.co/mistralai/Mixtral-8x22B model card",
    "databricks.com blog post verified",
    "official HuggingFace model card",
    "official HuggingFace config",
    "official GitHub repository",
    "official lab blog post",
}

ALLOWED_REL = ["INTRODUCES", "REUSES", "MODIFIES", "REMOVES"]


def taxonomy_report() -> dict:
    return make_report(
        report_id="taxonomy",
        title="KAIG Contribution Taxonomy",
        answer="Allowed enums for claim contributions (used by the Contribute flow).",
        evidence=[
            {
                "rel": ALLOWED_REL,
                "verified_by": sorted(ALLOWED_VERIFIED_BY),
                "component_uid_source": "GET /components",
                "model_source": "GET /models",
            }
        ],
        caveats=["verified_by is intentionally strict to keep provenance consistent."],
        next_actions=["Use these values when submitting Claim PR files under contrib/claims/."],
        supporting_queries=["python scripts/validate.py", "python scripts/validate_claims.py"],
    )


def _validate_claim_contribution(data: dict, payload: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    model_names = {m["name"] for m in data.get("models", [])}
    component_uids = {c["uid"] for c in data.get("components", [])}
    paper_ids = {p["arxiv_id"] for p in data.get("papers", [])}
    existing_uids = {cl["uid"] for m in data.get("models", []) for cl in m.get("claims", [])}

    model = str(payload.get("model", "")).strip()
    claim = payload.get("claim", {})
    if not model:
        errors.append("model is required")
    elif model not in model_names:
        errors.append(f"unknown model: {model}")

    if not isinstance(claim, dict):
        errors.append("claim object is required")
        return errors, warnings

    uid = str(claim.get("uid", "")).strip()
    if not uid:
        errors.append("claim.uid is required")
    elif uid in existing_uids:
        errors.append(f"claim.uid already exists in seed: {uid}")

    rel = str(claim.get("rel", "")).strip().upper()
    if rel not in set(ALLOWED_REL):
        errors.append("claim.rel must be one of INTRODUCES, REUSES, MODIFIES, REMOVES")

    component_uid = str(claim.get("component_uid", "")).strip()
    if not component_uid:
        errors.append("claim.component_uid is required")
    elif component_uid not in component_uids:
        errors.append(f"unknown component_uid: {component_uid}")

    arxiv_id = str(claim.get("arxiv_id", "")).strip()
    if not arxiv_id:
        errors.append("claim.arxiv_id is required")
    elif arxiv_id != "TBD" and arxiv_id not in paper_ids:
        errors.append(f"arxiv_id not found in seed papers: {arxiv_id}")

    section = str(claim.get("section", "")).strip()
    if not section:
        errors.append("claim.section is required")

    quote = str(claim.get("quote", "")).strip()
    if not quote:
        errors.append("claim.quote is required")

    verified_by = str(claim.get("verified_by", "")).strip()
    if not verified_by:
        errors.append("claim.verified_by is required")
    elif verified_by not in ALLOWED_VERIFIED_BY:
        errors.append(f"claim.verified_by must be an allowed taxonomy value (got {verified_by!r})")

    verified_at = str(claim.get("verified_at", "")).strip()
    if not verified_at:
        warnings.append("claim.verified_at missing; preview endpoint usually fills it automatically")
    else:
        try:
            date.fromisoformat(verified_at)
        except ValueError:
            errors.append("claim.verified_at must be ISO date YYYY-MM-DD")

    return errors, warnings


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def claim_queue_report(data: dict) -> dict:
    items: list[dict] = []
    if CLAIMS_DIR.exists():
        for path in sorted(CLAIMS_DIR.glob("*.json")):
            try:
                payload = json.loads(path.read_text())
            except json.JSONDecodeError as exc:
                items.append({"path": _display_path(path), "ok": False, "errors": [f"invalid JSON: {exc}"]})
                continue
            errors, warnings = _validate_claim_contribution(data, payload)
            items.append(
                {
                    "path": _display_path(path),
                    "ok": len(errors) == 0,
                    "errors": errors,
                    "warnings": warnings,
                    "model": payload.get("model", ""),
                    "claim_uid": (payload.get("claim", {}) or {}).get("uid", ""),
                    "rel": (payload.get("claim", {}) or {}).get("rel", ""),
                    "component_uid": (payload.get("claim", {}) or {}).get("component_uid", ""),
                    "arxiv_id": (payload.get("claim", {}) or {}).get("arxiv_id", ""),
                }
            )

    ok_count = sum(1 for item in items if item.get("ok"))
    return make_report(
        report_id="claim-queue",
        title="Claim Review Queue",
        answer=(
            f"{len(items)} claim file(s) found under contrib/claims/. "
            f"{ok_count} pass validators, {len(items) - ok_count} need fixes."
        ),
        evidence=[{"items": items}],
        caveats=[
            "These files do not change seed/seed.json until a maintainer merges a PR that applies them.",
        ],
        next_actions=[
            "Fix blocking errors (schema/refs/taxonomy) until the file is mergeable.",
            "Open a PR with one claim file per change if possible.",
        ],
        supporting_queries=["python scripts/validate_claims.py"],
    )


def claim_preview_report(data: dict, payload: dict) -> dict:
    """
    Validate and normalize a single-claim "Claim PR" draft.

    Returns:
      - errors: blocking issues (won't pass CI)
      - warnings: non-blocking hints
      - suggested_path: contrib/claims/<filename>.json
      - contribution: {model, claim}
    """
    errors: list[str] = []
    warnings: list[str] = []

    model = str(payload.get("model", "")).strip()
    component_uid = str(payload.get("component_uid", "")).strip()
    rel = str(payload.get("rel", "")).strip().upper()
    arxiv_id = str(payload.get("arxiv_id", "")).strip()
    section = str(payload.get("section", "")).strip()
    quote = str(payload.get("quote", "")).strip()
    verified_by = str(payload.get("verified_by", "")).strip()
    verified_at = str(payload.get("verified_at", "")) or date.today().isoformat()

    if not model:
        errors.append("model is required")
    if not component_uid:
        errors.append("component_uid is required")
    if rel not in set(ALLOWED_REL):
        errors.append("rel must be one of INTRODUCES, REUSES, MODIFIES, REMOVES")
    if not arxiv_id:
        errors.append("arxiv_id is required (use TBD only for stub models; claims should be sourced)")
    if not section:
        errors.append("section is required")
    if not quote:
        errors.append("quote is required (verbatim)")
    if not verified_by:
        errors.append("verified_by is required")
    elif verified_by not in ALLOWED_VERIFIED_BY:
        errors.append(f"verified_by must be one of the allowed taxonomy values (got {verified_by!r})")

    try:
        date.fromisoformat(verified_at)
    except ValueError:
        errors.append("verified_at must be ISO date YYYY-MM-DD")

    model_names = {m["name"] for m in data.get("models", [])}
    component_uids = {c["uid"] for c in data.get("components", [])}
    paper_ids = {p["arxiv_id"] for p in data.get("papers", [])}
    existing_uids = {cl["uid"] for m in data.get("models", []) for cl in m.get("claims", [])}

    if model and model not in model_names:
        errors.append(f"unknown model: {model}")
    if component_uid and component_uid not in component_uids:
        errors.append(f"unknown component_uid: {component_uid}")
    if arxiv_id and arxiv_id != "TBD" and arxiv_id not in paper_ids:
        errors.append(f"arxiv_id not found in seed papers: {arxiv_id}")

    uid_base = f"{slugify(model)}-{slugify(component_uid)}-{slugify(rel)}"
    uid = uid_base
    if uid in existing_uids:
        warnings.append(f"uid collision with existing seed claim uid; appending date suffix ({verified_at})")
        uid = f"{uid_base}-{verified_at}"

    claim = {
        "uid": uid,
        "rel": rel,
        "component_uid": component_uid,
        "arxiv_id": arxiv_id,
        "section": section,
        "quote": quote,
        "verified_at": verified_at,
        "verified_by": verified_by,
    }

    suggested_filename = f"{slugify(model)}__{slugify(component_uid)}__{slugify(rel)}__{verified_at}.json"
    suggested_path = f"contrib/claims/{suggested_filename}"

    contribution = {"model": model, "claim": claim}
    file_content = json.dumps(contribution, indent=2, ensure_ascii=False) + "\n"
    return make_report(
        report_id="claim-preview",
        title="Claim PR Preview",
        answer="Generated a claim contribution file preview. Fix errors before submitting a PR.",
        evidence=[
            {
                "errors": errors,
                "warnings": warnings,
                "suggested_path": suggested_path,
                "contribution": contribution,
                "file_content": file_content,
                "merge_checklist": [
                    "Model exists in seed/seed.json",
                    "Component UID exists in seed/seed.json",
                    "Paper arxiv_id exists in seed papers",
                    "Section is specific (e.g. §3.1 or Table 2)",
                    "Quote is verbatim from the source",
                    "verified_by uses allowed taxonomy value",
                    "python scripts/validate_claims.py passes",
                ],
            }
        ],
        caveats=[
            "This preview does not mutate seed.json.",
            "A claim is only accepted when CI validators pass on the PR.",
        ],
        next_actions=[
            "Fix any blocking errors.",
            "Add the generated JSON under contrib/claims/ in a PR.",
            "Include a link to the source and any reviewer notes in the PR description.",
        ],
        supporting_queries=[
            "python scripts/validate_claims.py",
            "python scripts/validate.py",
        ],
    )

def source_links_for_model(model_name: str, packets: list[dict], *, limit: int = 8) -> list[dict]:
    model_slug = slugify(model_name)
    links = []
    seen = set()
    for packet in packets:
        packet_model = packet.get("model", "")
        packet_name = packet.get("_packet_name", "").removesuffix(".sources.json")
        if model_slug not in {slugify(packet_model), slugify(packet_name)}:
            continue
        for source in packet.get("sources", []):
            url = source.get("url", "")
            if not url or url in seen:
                continue
            source_class = source.get("source_class", "discovery_only")
            if source_class not in OFFICIAL_SOURCE_CLASSES and len(links) >= 3:
                continue
            seen.add(url)
            links.append(
                {
                    "url": url,
                    "title": source.get("title", url),
                    "source_class": source_class,
                    "accepted_for": source.get("accepted_for", ""),
                }
            )
            if len(links) >= limit:
                return links
    return links


def claim_visible(claim: dict, *, include_low_confidence: bool = False) -> bool:
    if not query.claim_is_verified(claim):
        return False
    confidence = query.claim_confidence(claim)
    return include_low_confidence or confidence != "low"


def iter_claim_rows(data: dict, *, include_low_confidence: bool = False) -> list[dict]:
    components = {component["uid"]: component for component in data["components"]}
    papers = paper_index(data)
    rows = []
    for model in data["models"]:
        for claim in model.get("claims", []):
            if not claim_visible(claim, include_low_confidence=include_low_confidence):
                continue
            component = components.get(claim["component_uid"], {})
            rows.append(
                {
                    "model": model["name"],
                    "model_year": model["year"],
                    "org": model["org"],
                    "rel": claim["rel"],
                    "component_uid": claim["component_uid"],
                    "component": component.get("name", claim["component_uid"]),
                    "component_type": component.get("type", "?"),
                    "section": claim.get("section", ""),
                    "quote": claim.get("quote", ""),
                    "verified_by": claim.get("verified_by", ""),
                    "confidence": query.claim_confidence(claim),
                    "arxiv_id": claim.get("arxiv_id", ""),
                    "source_url": source_url_for(claim.get("arxiv_id", ""), papers),
                }
            )
    return rows


def component_adoption_rows(data: dict, *, include_low_confidence: bool = False) -> list[dict]:
    components = {component["uid"]: component for component in data["components"]}
    removed = set()
    adoption = {}

    for row in iter_claim_rows(data, include_low_confidence=include_low_confidence):
        uid = row["component_uid"]
        if row["rel"] == "REMOVES":
            removed.add(uid)
            continue
        if row["rel"] not in ADOPTION_RELS:
            continue

        component = components.get(uid, {})
        info = adoption.setdefault(
            uid,
            {
                "uid": uid,
                "component": component.get("name", uid),
                "type": component.get("type", "?"),
                "orgs": set(),
                "models": set(),
                "first_year": row["model_year"],
                "last_year": row["model_year"],
                "sample_claim": row,
            },
        )
        info["orgs"].add(row["org"])
        info["models"].add(row["model"])
        info["first_year"] = min(info["first_year"], row["model_year"])
        info["last_year"] = max(info["last_year"], row["model_year"])
        if row["rel"] == "INTRODUCES":
            info["sample_claim"] = row

    rows = []
    for uid, info in adoption.items():
        year_span = max(info["last_year"] - info["first_year"], 1)
        rows.append(
            {
                "uid": uid,
                "component": info["component"],
                "type": info["type"],
                "n_orgs": len(info["orgs"]),
                "n_models": len(info["models"]),
                "first_year": info["first_year"],
                "last_year": info["last_year"],
                "removed": uid in removed,
                "velocity": round(len(info["models"]) / year_span, 2),
                "sample_claim": info["sample_claim"],
            }
        )
    return rows


def evidence_from_claim(row: dict) -> dict:
    return {
        "model": row["model"],
        "year": row["model_year"],
        "org": row["org"],
        "component_uid": row["component_uid"],
        "component": row["component"],
        "rel": row["rel"],
        "section": row["section"],
        "quote": truncate(row["quote"]),
        "verified_by": row["verified_by"],
        "confidence": row["confidence"],
        "arxiv_id": row["arxiv_id"],
        "source_url": row.get("source_url", fallback_source_url(row["arxiv_id"])),
    }


def make_report(
    *,
    report_id: str,
    title: str,
    answer: str,
    evidence: list[dict],
    caveats: list[str],
    next_actions: list[str],
    supporting_queries: list[str],
) -> dict:
    return {
        "report_id": report_id,
        "title": title,
        "answer": answer,
        "evidence": evidence,
        "caveats": caveats,
        "next_actions": next_actions,
        "supporting_queries": supporting_queries,
    }


def convergent_core_report(
    data: dict,
    *,
    min_orgs: int = 8,
    include_low_confidence: bool = False,
) -> dict:
    rows = [
        row
        for row in component_adoption_rows(data, include_low_confidence=include_low_confidence)
        if row["n_orgs"] >= min_orgs and not row["removed"]
    ]
    rows.sort(key=lambda row: (-row["n_orgs"], -row["n_models"], row["first_year"]))

    names = ", ".join(row["component"] for row in rows[:4])
    answer = (
        f"The strongest convergent-core candidates are {names}. "
        f"Each appears across at least {min_orgs} independent organizations and has no "
        "visible REMOVES claim in the verified KAIG slice."
    )
    evidence = [
        {
            "component": row["component"],
            "type": row["type"],
            "orgs": row["n_orgs"],
            "models": row["n_models"],
            "first_year": row["first_year"],
            "sample": evidence_from_claim(row["sample_claim"]),
        }
        for row in rows[:6]
    ]
    return make_report(
        report_id="convergent-core",
        title="Post-2023 Convergent Core",
        answer=answer,
        evidence=evidence,
        caveats=[
            "This is graph evidence, not a causal ablation result.",
            "Low-confidence claims are excluded unless include_low_confidence is set.",
        ],
        next_actions=[
            "Show the adoption timeline for each core component.",
            "Ask which lab first adopted a component and cite the exact paper quote.",
        ],
        supporting_queries=[
            "python scripts/query.py invariant_core",
            f"python scripts/graph.py shared_core --min-orgs {min_orgs}",
        ],
    )


def fastest_diffusion_report(
    data: dict,
    *,
    min_models: int = 5,
    include_low_confidence: bool = False,
) -> dict:
    rows = [
        row
        for row in component_adoption_rows(data, include_low_confidence=include_low_confidence)
        if row["n_models"] >= min_models
    ]
    rows.sort(key=lambda row: (-row["velocity"], -row["n_orgs"], row["first_year"]))

    leader = rows[0] if rows else None
    answer = (
        f"{leader['component']} has the highest observed adoption velocity in this slice "
        f"at {leader['velocity']} models/year."
        if leader
        else "No component has enough verified adopters to compute diffusion velocity."
    )
    evidence = [
        {
            "component": row["component"],
            "type": row["type"],
            "models": row["n_models"],
            "orgs": row["n_orgs"],
            "span": f"{row['first_year']}-{row['last_year']}",
            "velocity_models_per_year": row["velocity"],
            "removed": row["removed"],
            "sample": evidence_from_claim(row["sample_claim"]),
        }
        for row in rows[:8]
    ]
    return make_report(
        report_id="fastest-diffusion",
        title="Fastest-Spreading Architecture Ideas",
        answer=answer,
        evidence=evidence,
        caveats=[
            "Velocity is computed from KAIG model coverage, not every model ever released.",
            "A high velocity can reflect ecosystem coordination as well as technical quality.",
        ],
        next_actions=[
            "Open the diffusion report for the leader component.",
            "Compare diffusion against benchmark protocol-safe MMLU slices.",
        ],
        supporting_queries=[
            "python scripts/graph.py adoption_velocity --component rope",
            "python scripts/query.py diffusion --component rope",
        ],
    )


def resolve_model(data: dict, question_text: str, explicit_model: str | None) -> str:
    if explicit_model:
        return explicit_model
    lowered = question_text.lower()
    for model in data["models"]:
        if model["name"].lower() in lowered:
            return model["name"]
    return "LLaMA-3"


def resolve_component_uid(data: dict, question_text: str, explicit_component: str | None) -> str:
    components = data["components"]
    if explicit_component:
        lowered = explicit_component.lower()
        for component in components:
            if component["uid"].lower() == lowered or component["name"].lower() == lowered:
                return component["uid"]
        return explicit_component

    lowered = question_text.lower()
    for component in components:
        if component["uid"].lower() in lowered or component["name"].lower() in lowered:
            return component["uid"]
    return "rope"


def model_diff_report(
    data: dict,
    *,
    model_name: str,
    include_low_confidence: bool = False,
) -> dict:
    rows = [
        row
        for row in iter_claim_rows(data, include_low_confidence=include_low_confidence)
        if row["model"] == model_name
    ]
    rows.sort(key=lambda row: (row["rel"], row["component_type"], row["component"]))
    counts = {rel: sum(1 for row in rows if row["rel"] == rel) for rel in sorted(INNOVATION_RELS)}
    answer = (
        f"{model_name} has {sum(counts.values())} verified change claims "
        f"across INTRODUCES, MODIFIES, and REMOVES, plus "
        f"{sum(1 for row in rows if row['rel'] == 'REUSES')} REUSES claims."
    )
    evidence = [evidence_from_claim(row) for row in rows[:12]]
    return make_report(
        report_id="model-diff",
        title=f"Release Diff: {model_name}",
        answer=answer,
        evidence=evidence,
        caveats=[
            "The diff is claim-level. It does not imply the authors invented every component.",
            "Claims without verification metadata are excluded from this report.",
        ],
        next_actions=[
            "Ask for a novelty score for this model.",
            "Ask for exact quotes for any component in the diff.",
        ],
        supporting_queries=[
            f"python scripts/query.py diff --model {model_name}",
            f"python scripts/graph.py release_diff --model {model_name}",
        ],
    )


def pairwise_diff_report(
    data: dict,
    *,
    base_model: str,
    target_model: str,
    include_low_confidence: bool = False,
) -> dict:
    rows = iter_claim_rows(data, include_low_confidence=include_low_confidence)
    base_rows = [row for row in rows if row["model"] == base_model]
    target_rows = [row for row in rows if row["model"] == target_model]

    base_by_component = {row["component_uid"]: row for row in base_rows}
    target_by_component = {row["component_uid"]: row for row in target_rows}
    all_component_uids = sorted(set(base_by_component) | set(target_by_component))

    added = []
    removed = []
    relation_changed = []
    unchanged = []

    for uid in all_component_uids:
        base = base_by_component.get(uid)
        target = target_by_component.get(uid)
        if base is None and target is not None:
            added.append(evidence_from_claim(target))
        elif base is not None and target is None:
            removed.append(evidence_from_claim(base))
        elif base is not None and target is not None and base["rel"] != target["rel"]:
            relation_changed.append(
                {
                    "component": target["component"],
                    "component_uid": uid,
                    "base_rel": base["rel"],
                    "target_rel": target["rel"],
                    "target_evidence": evidence_from_claim(target),
                }
            )
        elif target is not None:
            unchanged.append(target["component"])

    answer = (
        f"Compared {base_model} to {target_model}: {len(added)} added components, "
        f"{len(removed)} absent-from-target components, and "
        f"{len(relation_changed)} relation changes in the verified claim slice."
    )
    return make_report(
        report_id="pairwise-diff",
        title=f"Pairwise Diff: {base_model} -> {target_model}",
        answer=answer,
        evidence=[
            {
                "base_model": base_model,
                "target_model": target_model,
                "added": added[:12],
                "removed": removed[:12],
                "relation_changed": relation_changed[:12],
                "unchanged_components_sample": unchanged[:12],
            }
        ],
        caveats=[
            "This compares claim presence, not full implementation equivalence.",
            "A missing claim can mean the component was not represented in KAIG for that model.",
        ],
        next_actions=[
            "Inspect target release diff for exact quotes.",
            "Use benchmark-risk before claiming that a diff improved benchmark performance.",
        ],
        supporting_queries=[
            f"python scripts/query.py diff --model {base_model}",
            f"python scripts/query.py diff --model {target_model}",
        ],
    )


def component_timeline_report(
    data: dict,
    *,
    component_uid: str,
    include_low_confidence: bool = False,
) -> dict:
    components = {component["uid"]: component for component in data["components"]}
    component = components.get(component_uid)
    if component is None:
        return make_report(
            report_id="component-timeline",
            title=f"Component Timeline: {component_uid}",
            answer=f"Unknown component: {component_uid}",
            evidence=[],
            caveats=["Component UID was not found in seed data."],
            next_actions=["Run python scripts/query.py diffusion --component rope as a known-good example."],
            supporting_queries=[],
        )

    rows = [
        row
        for row in iter_claim_rows(data, include_low_confidence=include_low_confidence)
        if row["component_uid"] == component_uid
    ]
    rows.sort(key=lambda row: (row["model_year"], row["model"], row["rel"]))

    adopters = [row for row in rows if row["rel"] in ADOPTION_RELS]
    removals = [row for row in rows if row["rel"] == "REMOVES"]
    by_year = {}
    for row in adopters:
        year = row["model_year"]
        by_year.setdefault(year, {"year": year, "models": [], "orgs": set()})
        by_year[year]["models"].append(row["model"])
        by_year[year]["orgs"].add(row["org"])

    timeline = [
        {
            "year": year,
            "models": sorted(info["models"]),
            "orgs": sorted(info["orgs"]),
        }
        for year, info in sorted(by_year.items())
    ]
    orgs = sorted({row["org"] for row in adopters})
    first = evidence_from_claim(adopters[0]) if adopters else None
    answer = (
        f"{component['name']} appears in {len({row['model'] for row in adopters})} "
        f"verified model releases across {len(orgs)} organizations."
    )
    return make_report(
        report_id="component-timeline",
        title=f"Component Timeline: {component['name']}",
        answer=answer,
        evidence=[
            {
                "component_uid": component_uid,
                "component": component["name"],
                "type": component["type"],
                "introduced_in": component.get("introduced_in"),
                "first_verified_model_use": first,
                "timeline": timeline,
                "organizations": orgs,
                "removals": [evidence_from_claim(row) for row in removals],
            }
        ],
        caveats=[
            "The timeline reflects verified KAIG coverage, not every public model release.",
            "Technique origin is stored separately from first model adoption.",
        ],
        next_actions=[
            "Compare this timeline with model benchmark protocol-safe slices.",
            "Inspect exact quotes for first use and later modifications.",
        ],
        supporting_queries=[
            f"python scripts/query.py diffusion --component {component_uid}",
            f"python scripts/graph.py adoption_velocity --component {component_uid}",
        ],
    )


def model_catalog_report(
    data: dict,
    *,
    claimed_only: bool = False,
    limit: int | None = None,
) -> dict:
    papers = paper_index(data)
    packets = load_source_packets()
    rows = []
    for model in data["models"]:
        claim_count = len(model.get("claims", []))
        benchmark_count = len(model.get("benchmark_protocols", []))
        if claimed_only and claim_count == 0:
            continue
        source_id = model.get("arxiv_id", "")
        paper = papers.get(source_id, {})
        rows.append(
            {
                "name": model["name"],
                "year": model["year"],
                "org": model["org"],
                "architecture": model["architecture"],
                "params_total_B": model.get("params_total_B"),
                "params_active_B": model.get("params_active_B"),
                "context_length": model.get("context_length"),
                "arxiv_id": source_id,
                "source_title": paper.get("title"),
                "source_url": source_url_for(source_id, papers),
                "source_links": source_links_for_model(model["name"], packets),
                "license": model.get("license"),
                "derives_from": model.get("derives_from", []),
                "n_claims": claim_count,
                "n_benchmarks": benchmark_count,
                "has_claims": claim_count > 0,
            }
        )
    rows.sort(key=lambda row: (row["year"], row["org"], row["name"]))
    visible_rows = rows[:limit] if limit else rows
    return make_report(
        report_id="model-catalog",
        title="Model Catalog",
        answer=f"Found {len(rows)} model(s){' with claims' if claimed_only else ''}.",
        evidence=visible_rows,
        caveats=[
            "Stub models may have metadata without claim-backed architecture evidence.",
            "Use release diff or verified claims before citing a model's architecture.",
        ],
        next_actions=[
            "Filter to claim-backed models for demo-safe choices.",
            "Open a release diff for any model before making architecture claims.",
        ],
        supporting_queries=[
            "python scripts/query.py scale",
            "python scripts/graph.py branches",
        ],
    )


def evidence_report(
    data: dict,
    *,
    model_name: str | None = None,
    component_uid: str | None = None,
    limit: int | None = 20,
    include_low_confidence: bool = False,
) -> dict:
    rows = iter_claim_rows(data, include_low_confidence=include_low_confidence)
    if model_name:
        rows = [row for row in rows if row["model"] == model_name]
    if component_uid:
        rows = [row for row in rows if row["component_uid"] == component_uid]
    rows.sort(key=lambda row: (row["model_year"], row["model"], row["component_type"], row["component"]))
    visible_rows = rows[:limit] if limit else rows

    filters = []
    if model_name:
        filters.append(f"model={model_name}")
    if component_uid:
        filters.append(f"component={component_uid}")
    scope = ", ".join(filters) if filters else "all verified visible claims"
    return make_report(
        report_id="evidence",
        title="Evidence Claims",
        answer=f"Found {len(rows)} quote-backed claim(s) for {scope}.",
        evidence=[evidence_from_claim(row) for row in visible_rows],
        caveats=[
            "Quotes are truncated for report readability; inspect seed data for full text.",
            "Low-confidence claims are excluded unless include_low_confidence is set.",
        ],
        next_actions=[
            "Use the model diff or component timeline report for context around these claims.",
            "Never cite a claim without its section, quote, and provenance.",
        ],
        supporting_queries=[
            f"python scripts/query.py claim --model {model_name or 'LLaMA-3'}",
            f"python scripts/query.py diffusion --component {component_uid or 'rope'}",
        ],
    )


def demo_bundle(data: dict) -> dict:
    def safe_report(label: str, builder):
        try:
            return builder()
        except Exception as exc:  # pragma: no cover - protects live demo flow.
            return make_report(
                report_id=f"demo-error-{label}",
                title=f"Demo Step Unavailable: {label}",
                answer=(
                    "This demo step failed to render, but the bundle stayed alive. "
                    "Run validators after the presentation to inspect the underlying issue."
                ),
                evidence=[{"error": str(exc)}],
                caveats=["This fallback is only used by the demo bundle command."],
                next_actions=[
                    "Run python scripts/validate.py.",
                    "Run python -m unittest discover -s tests.",
                ],
                supporting_queries=["python scripts/atlas.py demo"],
            )

    reports = [
        safe_report("core", lambda: convergent_core_report(data)),
        safe_report("rope", lambda: component_timeline_report(data, component_uid="rope")),
        safe_report(
            "llama-diff",
            lambda: pairwise_diff_report(data, base_model="LLaMA-2", target_model="LLaMA-3"),
        ),
        safe_report("deepseek-novelty", lambda: novelty_report(data, model_name="DeepSeek-V3")),
        safe_report("benchmark-risk", lambda: benchmark_risk_report(data)),
        safe_report("source-discovery", source_discovery_report),
    ]
    return {
        "bundle_id": "hacknation-demo",
        "title": "KAIG Atlas Hacknation Demo Bundle",
        "reports": reports,
        "demo_order": [report["report_id"] for report in reports],
        "caveat": "All reports are evidence-backed views over local KAIG data; source packets are discovery leads only.",
    }


def component_catalog_report(
    data: dict,
    *,
    component_type: str | None = None,
    limit: int | None = None,
    include_low_confidence: bool = False,
) -> dict:
    papers = paper_index(data)
    adoption_rows = {
        row["uid"]: row
        for row in component_adoption_rows(data, include_low_confidence=include_low_confidence)
    }
    rows = []
    for component in data["components"]:
        if component_type and component["type"] != component_type:
            continue
        adoption = adoption_rows.get(component["uid"], {})
        source_id = component.get("introduced_in", "")
        paper = papers.get(source_id, {})
        rows.append(
            {
                "uid": component["uid"],
                "name": component["name"],
                "type": component["type"],
                "description": component["description"],
                "introduced_in": source_id,
                "source_title": paper.get("title"),
                "source_url": source_url_for(source_id, papers),
                "n_orgs": adoption.get("n_orgs", 0),
                "n_models": adoption.get("n_models", 0),
                "first_year": adoption.get("first_year"),
                "last_year": adoption.get("last_year"),
                "removed": adoption.get("removed", False),
            }
        )
    rows.sort(
        key=lambda row: (
            -row["n_orgs"],
            -row["n_models"],
            row["type"],
            row["name"],
        )
    )
    visible_rows = rows[:limit] if limit else rows
    suffix = f" of type {component_type}" if component_type else ""
    return make_report(
        report_id="component-catalog",
        title="Component Catalog",
        answer=f"Found {len(rows)} component(s){suffix}.",
        evidence=visible_rows,
        caveats=[
            "Adoption counts use verified visible claims and current KAIG coverage.",
            "Technique origin is not the same as first model adoption.",
        ],
        next_actions=[
            "Open a component timeline for high-adoption components.",
            "Use core and diffusion reports before presenting ecosystem-level claims.",
        ],
        supporting_queries=[
            "python scripts/query.py invariant_core",
            "python scripts/graph.py component_centrality",
        ],
    )


def source_class_counts(packet: dict) -> dict:
    counts = {}
    for source in packet.get("sources", []):
        source_class = source.get("source_class", "unknown")
        counts[source_class] = counts.get(source_class, 0) + 1
    return counts


def source_review_flags(source: dict) -> list[str]:
    flags = []
    source_class = source.get("source_class", "")
    verification_rule = source.get("verification_rule", "")
    url = source.get("url", "")
    host = urlparse(url).netloc.lower()

    if "Confirm" in verification_rule:
        flags.append("requires official ownership confirmation")
    if source_class == "discovery_only":
        flags.append("discovery only")
    if source_class == "primary_paper_or_technical_report" and "/pdf/" in url:
        flags.append("prefer ar5iv/html or PDF direct read before quote extraction")
    if host.endswith("huggingface.co"):
        owner = urlparse(url).path.strip("/").split("/", 1)[0]
        if owner.lower() in {"lmstudio-community", "thebloke", "maddes8cht", "backyardai"}:
            flags.append("community mirror, not official model owner")
    return flags


def candidate_primary_sources(packet: dict, limit: int = 5) -> list[dict]:
    ranked = sorted(
        packet.get("sources", []),
        key=lambda source: (source.get("rank", 999), -(source.get("tavily_score") or 0)),
    )
    candidates = []
    for source in ranked[:limit]:
        candidates.append(
            {
                "url": source.get("url"),
                "title": source.get("title"),
                "source_class": source.get("source_class"),
                "rank": source.get("rank"),
                "accepted_for": source.get("accepted_for"),
                "verification_rule": source.get("verification_rule"),
                "review_flags": source_review_flags(source),
            }
        )
    return candidates


def curation_readiness(packet: dict) -> dict:
    counts = source_class_counts(packet)
    primary = counts.get("primary_paper_or_technical_report", 0)
    hf = counts.get("official_huggingface_model_card", 0)
    config = counts.get("official_huggingface_config", 0)
    github = counts.get("official_github_repository", 0)

    score = min(100, primary * 35 + hf * 15 + config * 10 + github * 8)
    if primary:
        next_step = "Read the primary paper/report and extract exact quotes."
    elif hf or config or github:
        next_step = "Confirm official ownership, then extract config/model-card evidence."
    else:
        next_step = "Run a narrower search for primary papers or official model repositories."

    return {
        "score": score,
        "has_primary_source": primary > 0,
        "has_official_fallback": (hf + config + github) > 0,
        "recommended_next_step": next_step,
    }


def source_discovery_report(
    *,
    packet_name: str | None = None,
    packet_dir: Path = PACKET_DIR,
) -> dict:
    packets = load_source_packets(packet_dir)
    if packet_name:
        normalized = packet_name.removesuffix(".sources.json")
        packets = [
            packet
            for packet in packets
            if packet["_packet_name"].removesuffix(".sources.json") == normalized
            or packet.get("model", "").lower().replace(" ", "-") == normalized.lower()
        ]

    summaries = []
    for packet in packets:
        sources = packet.get("sources", [])
        class_counts = source_class_counts(packet)
        rank_1_to_4 = sum(1 for source in sources if source.get("rank", 999) <= 4)
        summaries.append(
            {
                "packet": packet["_packet_name"],
                "model": packet.get("model"),
                "org": packet.get("org"),
                "generated_at": packet.get("generated_at"),
                "mode": packet.get("mode"),
                "total_sources": len(sources),
                "reviewable_sources": rank_1_to_4,
                "source_class_counts": class_counts,
                "curation_readiness": curation_readiness(packet),
                "top_candidates": candidate_primary_sources(packet),
            }
        )
    summaries.sort(
        key=lambda summary: (
            -summary["curation_readiness"]["score"],
            summary["model"] or "",
        )
    )

    title = "Source Discovery Packets" if packet_name is None else f"Source Packet: {packet_name}"
    if summaries:
        answer = f"Found {len(summaries)} source packet(s) ready for review."
    else:
        answer = "No matching source packets found."

    return make_report(
        report_id="source-discovery",
        title=title,
        answer=answer,
        evidence=summaries,
        caveats=[
            "Tavily packets are discovery leads only; snippets are not claim evidence.",
            "A curator must directly read primary/official sources before editing seed data.",
        ],
        next_actions=[
            "Open the highest-ranked primary paper or official model card.",
            "Extract exact sections and verbatim quotes only after reading the source directly.",
        ],
        supporting_queries=[
            "python scripts/tavily_research.py --model <ModelName> --org <Org>",
            "python scripts/validate.py",
        ],
    )


def curation_prompt_report(
    *,
    packet_name: str,
    packet_dir: Path = PACKET_DIR,
) -> dict:
    packet_report = source_discovery_report(packet_name=packet_name, packet_dir=packet_dir)
    if not packet_report["evidence"]:
        return make_report(
            report_id="curation-prompt",
            title=f"Curation Prompt: {packet_name}",
            answer=f"No source packet found for {packet_name}.",
            evidence=[],
            caveats=["Run Tavily discovery before generating a curation prompt."],
            next_actions=["python scripts/tavily_research.py --model <ModelName> --org <Org>"],
            supporting_queries=[],
        )

    summary = packet_report["evidence"][0]
    top_candidates = summary.get("top_candidates", [])
    primary_candidates = [
        source
        for source in top_candidates
        if source.get("source_class") == "primary_paper_or_technical_report"
    ]
    official_candidates = [
        source
        for source in top_candidates
        if source.get("source_class") != "discovery_only"
    ]
    preferred_sources = primary_candidates or official_candidates

    prompt = {
        "role": "You are curating a new KAIG model entry.",
        "model": summary.get("model"),
        "org": summary.get("org"),
        "packet": summary.get("packet"),
        "preferred_sources": preferred_sources,
        "instructions": [
            "Read the preferred primary or official source directly.",
            "Do not treat Tavily snippets as evidence.",
            "Extract architecture claims only with exact section and verbatim quote.",
            "Record derives_from only when the source explicitly states lineage.",
            "Record benchmark rows only from cited tables/sections with protocol details.",
            "Do not edit seed.json until all claims have source-backed evidence.",
            "Run validators and tests after any curation edit.",
        ],
        "required_checks": [
            "python scripts/validate.py",
            "python scripts/validate_arxiv.py",
            "python scripts/validate_packets.py",
            "python -m unittest discover -s tests",
        ],
    }
    return make_report(
        report_id="curation-prompt",
        title=f"Curation Prompt: {summary.get('model')}",
        answer=(
            f"Prepared a strict curation prompt for {summary.get('model')} "
            f"using {len(preferred_sources)} preferred source candidate(s)."
        ),
        evidence=[prompt],
        caveats=[
            "This prompt is an instruction scaffold, not evidence.",
            "The curator must read sources directly before writing claims.",
        ],
        next_actions=[
            "Give this prompt to a curation agent only when seed edits are allowed.",
            "Prefer packets with primary paper/report candidates.",
        ],
        supporting_queries=[
            f"python scripts/atlas.py sources --packet {packet_name}",
            "python scripts/validate.py",
        ],
    )


def novelty_report(
    data: dict,
    *,
    model_name: str,
    include_low_confidence: bool = False,
) -> dict:
    rows = [
        row
        for row in iter_claim_rows(data, include_low_confidence=include_low_confidence)
        if row["model"] == model_name
    ]
    total = len(rows)
    rel_counts = {rel: sum(1 for row in rows if row["rel"] == rel) for rel in sorted(ADOPTION_RELS)}
    rel_counts["REMOVES"] = sum(1 for row in rows if row["rel"] == "REMOVES")
    weighted = (
        rel_counts.get("INTRODUCES", 0)
        + 0.7 * rel_counts.get("MODIFIES", 0)
        + 0.5 * rel_counts.get("REMOVES", 0)
    )
    score = round((weighted / total) * 100) if total else 0
    if score >= 60:
        label = "highly novel"
    elif score >= 30:
        label = "meaningfully recombined"
    else:
        label = "mostly inherited"

    evidence_rows = [row for row in rows if row["rel"] in INNOVATION_RELS] or rows
    answer = (
        f"{model_name} scores {score}/100 on the KAIG novelty heuristic: {label}. "
        "The score weights INTRODUCES, MODIFIES, and REMOVES claims against all "
        "verified architecture claims for the release."
    )
    evidence = {
        "model": model_name,
        "score": score,
        "label": label,
        "rel_counts": rel_counts,
        "claims": [evidence_from_claim(row) for row in evidence_rows[:12]],
    }
    return make_report(
        report_id="novelty-score",
        title=f"Architecture Novelty: {model_name}",
        answer=answer,
        evidence=[evidence],
        caveats=[
            "This is a transparent heuristic, not a peer-reviewed novelty metric.",
            "A low score can still describe an important model if scale, data, or training changed.",
        ],
        next_actions=[
            "Compare this model against another release diff.",
            "Inspect the exact quotes behind each INTRODUCES or MODIFIES claim.",
        ],
        supporting_queries=[
            f"python scripts/query.py branch_profile --model {model_name}",
            f"python scripts/graph.py release_summary --model {model_name}",
        ],
    )


def benchmark_risk_report(data: dict, *, model_name: str | None = None) -> dict:
    rows = []
    protocols_by_benchmark = {}
    for model in data["models"]:
        if model_name and model["name"] != model_name:
            continue
        for benchmark in model.get("benchmark_protocols", []):
            protocol = (benchmark["shots"], benchmark["harness"])
            protocols_by_benchmark.setdefault(benchmark["benchmark"], set()).add(protocol)
            risk_flags = []
            if benchmark.get("provenance_confidence") != "high":
                risk_flags.append(f"{benchmark.get('provenance_confidence')} provenance")
            if benchmark["harness"] != "reported":
                risk_flags.append(f"{benchmark['harness']} harness")
            if "(it model)" in benchmark.get("source", "").lower():
                risk_flags.append("instruction-tuned phase")
            if risk_flags:
                rows.append(
                    {
                        "model": model["name"],
                        "benchmark": benchmark["benchmark"],
                        "score": benchmark["score"],
                        "shots": benchmark["shots"],
                        "harness": benchmark["harness"],
                        "source": benchmark["source"],
                        "risk_flags": risk_flags,
                    }
                )

    mixed_protocols = [
        {"benchmark": name, "protocols": sorted(protocols)}
        for name, protocols in protocols_by_benchmark.items()
        if len(protocols) > 1
    ]
    answer = (
        f"Found {len(rows)} benchmark rows with explicit comparison risk flags"
        + (f" for {model_name}." if model_name else " across the dataset.")
    )
    return make_report(
        report_id="benchmark-risk",
        title="Benchmark Comparison Risk",
        answer=answer,
        evidence=[
            {
                "flagged_rows": rows[:12],
                "mixed_protocol_benchmarks": mixed_protocols[:12],
            }
        ],
        caveats=[
            "Protocol risk does not mean the score is wrong; it means comparison needs care.",
            "Strict aggregate queries default to reported 5-shot base-model MMLU where possible.",
        ],
        next_actions=[
            "Use protocol-safe MMLU before claiming architecture-performance correlation.",
            "Drill into a single model benchmark report before making a leaderboard claim.",
        ],
        supporting_queries=[
            "python scripts/query.py harness_compare",
            "python scripts/query.py arch_vs_bench",
        ],
    )


def answer(
    question_text: str,
    *,
    model: str | None = None,
    component: str | None = None,
    packet: str | None = None,
    include_low_confidence: bool = False,
    data: dict | None = None,
) -> dict:
    data = data or load_data()
    lowered = question_text.lower()

    if any(token in lowered for token in ("source", "packet", "curation", "tavily")):
        return source_discovery_report(packet_name=packet)
    if any(token in lowered for token in ("timeline", "component")):
        component_uid = resolve_component_uid(data, question_text, component)
        return component_timeline_report(
            data,
            component_uid=component_uid,
            include_low_confidence=include_low_confidence,
        )
    if any(token in lowered for token in ("benchmark", "mmlu", "protocol", "leaderboard")):
        return benchmark_risk_report(data, model_name=model)
    if any(token in lowered for token in ("novel", "novelty", "copy", "recombined")):
        model_name = resolve_model(data, question_text, model)
        return novelty_report(
            data,
            model_name=model_name,
            include_low_confidence=include_low_confidence,
        )
    if any(token in lowered for token in ("diff", "changed", "introduce", "remove")):
        model_name = resolve_model(data, question_text, model)
        return model_diff_report(
            data,
            model_name=model_name,
            include_low_confidence=include_low_confidence,
        )
    if any(token in lowered for token in ("spread", "fast", "velocity", "diffusion")):
        return fastest_diffusion_report(data, include_low_confidence=include_low_confidence)
    return convergent_core_report(data, include_low_confidence=include_low_confidence)


def report_to_markdown(report: dict) -> str:
    lines = [f"# {report['title']}", "", report["answer"], ""]
    if report["evidence"]:
        lines.append("## Evidence")
        for item in report["evidence"]:
            lines.append(f"- {json.dumps(item, ensure_ascii=False)}")
        lines.append("")
    if report["caveats"]:
        lines.append("## Caveats")
        for caveat in report["caveats"]:
            lines.append(f"- {caveat}")
        lines.append("")
    if report["supporting_queries"]:
        lines.append("## Supporting Queries")
        for command in report["supporting_queries"]:
            lines.append(f"- `{command}`")
    return "\n".join(lines).rstrip()


def openapi_schema() -> dict:
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "KAIG Atlas API",
            "version": "0.1.0",
            "description": "Local evidence-backed API for KAIG model architecture reports.",
        },
        "paths": {
            "/health": {"get": {"summary": "Service health"}},
            "/questions": {"get": {"summary": "Prepared demo questions"}},
            "/demo": {"get": {"summary": "Hacknation demo report bundle"}},
            "/ask": {"get": {"summary": "Route a natural-language research question"}},
            "/core": {"get": {"summary": "Convergent-core component report"}},
            "/models": {"get": {"summary": "Model catalog"}},
            "/components": {"get": {"summary": "Component catalog"}},
            "/evidence": {"get": {"summary": "Quote-backed claim evidence"}},
            "/diff": {"get": {"summary": "Single model release diff"}},
            "/novelty": {"get": {"summary": "Model architecture novelty heuristic"}},
            "/component": {"get": {"summary": "Component adoption timeline"}},
            "/timeline": {"get": {"summary": "Component adoption timeline alias"}},
            "/compare": {"get": {"summary": "Pairwise model comparison"}},
            "/benchmark-risk": {"get": {"summary": "Benchmark protocol risk report"}},
            "/sources": {"get": {"summary": "Tavily source packet review"}},
            "/curation-prompt": {"get": {"summary": "Strict prompt for source-backed curation"}},
            "/taxonomy": {"get": {"summary": "Contribution taxonomy enums"}},
            "/claims/queue": {"get": {"summary": "List contrib/claims files + validation status"}},
            "/claim/preview": {"post": {"summary": "Validate and normalize a Claim PR draft"}},
            "/openapi.json": {"get": {"summary": "OpenAPI schema"}},
        },
    }


class AtlasHandler(BaseHTTPRequestHandler):
    server_version = "KAIGAtlas/0.1"

    def write_json(self, status: int, payload: dict | list) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        include_low = params.get("include_low_confidence", ["false"])[0].lower() == "true"
        if parsed.path == "/":
            self.write_json(
                200,
                {
                    "service": "kaig-atlas",
                    "message": "KAIG Atlas is running. Open /questions or /demo.",
                    "quick_links": [
                        "/health",
                        "/questions",
                        "/demo",
                        "/core",
                        "/component?uid=rope",
                        "/compare?base=LLaMA-2&target=LLaMA-3",
                        "/sources",
                        "/openapi.json",
                    ],
                },
            )
            return
        if parsed.path == "/health":
            self.write_json(200, {"ok": True, "service": "kaig-atlas"})
            return
        if parsed.path == "/questions":
            self.write_json(200, DEMO_QUESTIONS)
            return
        if parsed.path == "/demo":
            self.write_json(200, demo_bundle(load_data()))
            return
        if parsed.path == "/openapi.json":
            self.write_json(200, openapi_schema())
            return
        if parsed.path == "/taxonomy":
            self.write_json(200, taxonomy_report())
            return
        if parsed.path == "/claims/queue":
            self.write_json(200, claim_queue_report(load_data()))
            return
        if parsed.path == "/ask":
            question_text = params.get("question", [""])[0]
            model = params.get("model", [None])[0]
            component = params.get("component", [None])[0]
            packet = params.get("packet", [None])[0]
            self.write_json(
                200,
                answer(
                    question_text,
                    model=model,
                    component=component,
                    packet=packet,
                    include_low_confidence=include_low,
                ),
            )
            return
        if parsed.path == "/core":
            min_orgs = int(params.get("min_orgs", ["8"])[0])
            self.write_json(
                200,
                convergent_core_report(
                    load_data(),
                    min_orgs=min_orgs,
                    include_low_confidence=include_low,
                ),
            )
            return
        if parsed.path == "/models":
            claimed_only = params.get("claimed_only", ["false"])[0].lower() == "true"
            limit = params.get("limit", [None])[0]
            self.write_json(
                200,
                model_catalog_report(
                    load_data(),
                    claimed_only=claimed_only,
                    limit=int(limit) if limit else None,
                ),
            )
            return
        if parsed.path == "/components":
            component_type = params.get("type", [None])[0]
            limit = params.get("limit", [None])[0]
            self.write_json(
                200,
                component_catalog_report(
                    load_data(),
                    component_type=component_type,
                    limit=int(limit) if limit else None,
                    include_low_confidence=include_low,
                ),
            )
            return
        if parsed.path == "/evidence":
            model = params.get("model", [None])[0]
            component = params.get("component", [None])[0]
            limit = params.get("limit", ["20"])[0]
            self.write_json(
                200,
                evidence_report(
                    load_data(),
                    model_name=model,
                    component_uid=component,
                    limit=int(limit) if limit else None,
                    include_low_confidence=include_low,
                ),
            )
            return
        if parsed.path == "/diff":
            model = params.get("model", ["LLaMA-3"])[0]
            self.write_json(
                200,
                model_diff_report(
                    load_data(),
                    model_name=model,
                    include_low_confidence=include_low,
                ),
            )
            return
        if parsed.path == "/novelty":
            model = params.get("model", ["DeepSeek-V3"])[0]
            self.write_json(
                200,
                novelty_report(
                    load_data(),
                    model_name=model,
                    include_low_confidence=include_low,
                ),
            )
            return
        if parsed.path in {"/component", "/timeline"}:
            component = params.get("uid", params.get("component", ["rope"]))[0]
            self.write_json(
                200,
                component_timeline_report(
                    load_data(),
                    component_uid=component,
                    include_low_confidence=include_low,
                ),
            )
            return
        if parsed.path == "/compare":
            base = params.get("base", ["LLaMA-2"])[0]
            target = params.get("target", ["LLaMA-3"])[0]
            self.write_json(
                200,
                pairwise_diff_report(
                    load_data(),
                    base_model=base,
                    target_model=target,
                    include_low_confidence=include_low,
                ),
            )
            return
        if parsed.path == "/benchmark-risk":
            model = params.get("model", [None])[0]
            self.write_json(200, benchmark_risk_report(load_data(), model_name=model))
            return
        if parsed.path == "/sources":
            packet = params.get("packet", [None])[0]
            self.write_json(200, source_discovery_report(packet_name=packet))
            return
        if parsed.path == "/curation-prompt":
            packet = params.get("packet", ["deepseek-coder-v2"])[0]
            self.write_json(200, curation_prompt_report(packet_name=packet))
            return
        self.write_json(404, {"error": "unknown endpoint"})

    def do_POST(self) -> None:  # noqa: N802
        parsed_path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        if parsed_path == "/claim/preview":
            self.write_json(200, claim_preview_report(load_data(), payload))
            return
        if parsed_path != "/ask":
            self.write_json(404, {"error": "unknown endpoint"})
            return
        self.write_json(
            200,
            answer(
                payload.get("question", ""),
                model=payload.get("model"),
                component=payload.get("component"),
                packet=payload.get("packet"),
                include_low_confidence=payload.get("include_low_confidence", False),
            ),
        )


def serve(host: str, port: int) -> None:
    httpd = HTTPServer((host, port), AtlasHandler)
    print(f"KAIG Atlas listening on http://{host}:{port}")
    print(f"Open: http://{host}:{port}/")
    print(f"Demo: http://{host}:{port}/demo")
    print("Stop with Ctrl+C.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nKAIG Atlas stopped.")
    finally:
        httpd.server_close()


def add_report_format_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--include-low-confidence", action="store_true")


def print_report(report: dict, output_format: str) -> None:
    if output_format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(report_to_markdown(report))


def main() -> int:
    parser = argparse.ArgumentParser(description="KAIG Atlas backend")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ask_parser = subparsers.add_parser("ask", help="Answer an evidence-backed research question")
    ask_parser.add_argument("question", help="Natural-language question")
    ask_parser.add_argument("--model", help="Optional model focus")
    ask_parser.add_argument("--component", help="Optional component UID focus")
    ask_parser.add_argument("--packet", help="Optional source packet focus")
    add_report_format_args(ask_parser)

    core_parser = subparsers.add_parser("core", help="Report shared convergent-core candidates")
    core_parser.add_argument("--min-orgs", type=int, default=8)
    add_report_format_args(core_parser)

    diff_parser = subparsers.add_parser("diff", help="Report one model release diff")
    diff_parser.add_argument("--model", default="LLaMA-3")
    add_report_format_args(diff_parser)

    novelty_parser = subparsers.add_parser("novelty", help="Score model architecture novelty")
    novelty_parser.add_argument("--model", default="DeepSeek-V3")
    add_report_format_args(novelty_parser)

    component_parser = subparsers.add_parser("component", help="Report component adoption timeline")
    component_parser.add_argument("component", help="Component UID, e.g. rope")
    add_report_format_args(component_parser)

    compare_parser = subparsers.add_parser("compare", help="Compare claims between two models")
    compare_parser.add_argument("--base", default="LLaMA-2")
    compare_parser.add_argument("--target", default="LLaMA-3")
    add_report_format_args(compare_parser)

    benchmark_parser = subparsers.add_parser("benchmark-risk", help="Report benchmark protocol risks")
    benchmark_parser.add_argument("--model", help="Optional model focus")
    add_report_format_args(benchmark_parser)

    sources_parser = subparsers.add_parser("sources", help="Review Tavily source packets")
    sources_parser.add_argument("--packet", help="Optional packet slug or filename")
    add_report_format_args(sources_parser)

    curation_parser = subparsers.add_parser(
        "curation-prompt",
        help="Generate a strict curation prompt from a source packet",
    )
    curation_parser.add_argument("--packet", required=True)
    add_report_format_args(curation_parser)

    models_parser = subparsers.add_parser("models", help="List model catalog metadata")
    models_parser.add_argument("--claimed-only", action="store_true")
    models_parser.add_argument("--limit", type=int)
    add_report_format_args(models_parser)

    components_parser = subparsers.add_parser("components", help="List component catalog metadata")
    components_parser.add_argument("--type", dest="component_type")
    components_parser.add_argument("--limit", type=int)
    add_report_format_args(components_parser)

    evidence_parser = subparsers.add_parser("evidence", help="List quote-backed claims")
    evidence_parser.add_argument("--model")
    evidence_parser.add_argument("--component")
    evidence_parser.add_argument("--limit", type=int, default=20)
    add_report_format_args(evidence_parser)

    demo_parser = subparsers.add_parser("demo", help="Print the full Hacknation demo bundle")
    demo_parser.add_argument("--format", choices=["json"], default="json")

    openapi_parser = subparsers.add_parser("openapi", help="Print OpenAPI schema JSON")
    openapi_parser.add_argument("--format", choices=["json"], default="json")

    serve_parser = subparsers.add_parser("serve", help="Start the stdlib HTTP API")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8765)

    args = parser.parse_args()
    if args.command == "serve":
        serve(args.host, args.port)
        return 0
    if args.command == "demo":
        print(json.dumps(demo_bundle(load_data()), indent=2, ensure_ascii=False))
        return 0
    if args.command == "openapi":
        print(json.dumps(openapi_schema(), indent=2, ensure_ascii=False))
        return 0

    data = load_data()
    if args.command == "ask":
        report = answer(
            args.question,
            model=args.model,
            component=args.component,
            packet=args.packet,
            include_low_confidence=args.include_low_confidence,
            data=data,
        )
    elif args.command == "core":
        report = convergent_core_report(
            data,
            min_orgs=args.min_orgs,
            include_low_confidence=args.include_low_confidence,
        )
    elif args.command == "diff":
        report = model_diff_report(
            data,
            model_name=args.model,
            include_low_confidence=args.include_low_confidence,
        )
    elif args.command == "novelty":
        report = novelty_report(
            data,
            model_name=args.model,
            include_low_confidence=args.include_low_confidence,
        )
    elif args.command == "component":
        report = component_timeline_report(
            data,
            component_uid=args.component,
            include_low_confidence=args.include_low_confidence,
        )
    elif args.command == "compare":
        report = pairwise_diff_report(
            data,
            base_model=args.base,
            target_model=args.target,
            include_low_confidence=args.include_low_confidence,
        )
    elif args.command == "benchmark-risk":
        report = benchmark_risk_report(data, model_name=args.model)
    elif args.command == "sources":
        report = source_discovery_report(packet_name=args.packet)
    elif args.command == "curation-prompt":
        report = curation_prompt_report(packet_name=args.packet)
    elif args.command == "models":
        report = model_catalog_report(
            data,
            claimed_only=args.claimed_only,
            limit=args.limit,
        )
    elif args.command == "components":
        report = component_catalog_report(
            data,
            component_type=args.component_type,
            limit=args.limit,
            include_low_confidence=args.include_low_confidence,
        )
    elif args.command == "evidence":
        report = evidence_report(
            data,
            model_name=args.model,
            component_uid=args.component,
            limit=args.limit,
            include_low_confidence=args.include_low_confidence,
        )
    else:  # pragma: no cover - argparse prevents this
        raise ValueError(f"Unhandled command: {args.command}")

    print_report(report, args.format)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
