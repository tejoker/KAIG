"""
Validates seed.json before ingestion:
- All claim UIDs unique
- All component_uid refs exist
- All arxiv_id refs exist in papers
- No claim missing section or quote (except TBD)
"""

import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ARXIV_RE = re.compile(r"^\d{2}\d{2}\.\d{4,5}$")

SEED_PATH = Path(__file__).parent.parent / "seed" / "seed.json"
SCHEMA_PATH = Path(__file__).parent.parent / "schema" / "seed.schema.json"

ALLOWED_REL = {"INTRODUCES", "REUSES", "MODIFIES", "REMOVES"}
ALLOWED_ARCHITECTURE = {"dense", "moe"}
ALLOWED_HARNESS = {"reported", "lm-eval", "internal"}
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

VERIFIED_BY_CONFIDENCE = {
    "ar5iv HTML": "high",
    "PDF direct download verified": "high",
    "Meta blog — arxiv paper withdrawn": "low",
    "arxiv abstract — paper withdrawn": "low",
    "huggingface.co/tiiuae/falcon-180B model card": "medium",
    "huggingface.co/mistralai/Mixtral-8x22B model card": "medium",
    "databricks.com blog post verified": "medium",
    "official HuggingFace model card": "medium",
    "official HuggingFace config": "medium",
    "official GitHub repository": "medium",
    "official lab blog post": "medium",
}


def _format_schema_path(error):
    path = "$"
    for part in error.absolute_path:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}"
    return path


def _schema_errors(data):
    schema = json.loads(SCHEMA_PATH.read_text())
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = []
    for error in sorted(validator.iter_errors(data), key=lambda err: list(err.absolute_path)):
        errors.append(f"[schema]{_format_schema_path(error)} {error.message}")
    return errors


def _is_non_empty_str(value):
    return isinstance(value, str) and value.strip() != ""


def _is_iso_date(value):
    if not _is_non_empty_str(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _build_ancestor_map(parent_map):
    ancestors = {}
    visiting = set()
    visited = set()
    cycles = []

    def dfs(node):
        if node in visited:
            return ancestors.get(node, set())
        if node in visiting:
            cycles.append(node)
            return set()

        visiting.add(node)
        acc = set()
        for p in parent_map.get(node, []):
            acc.add(p)
            acc.update(dfs(p))
        visiting.remove(node)
        visited.add(node)
        ancestors[node] = acc
        return acc

    for n in parent_map:
        dfs(n)

    return ancestors, cycles


def _validate_aliases(data, model_names, errors):
    """Enforce alias_of semantics:
    - Target model must exist.
    - Aliases cannot carry their own claims or derives_from edges.
    - Aliases cannot chain (must point at a real model, not another alias).
    - Aliases cannot form cycles.
    """
    alias_map = {}
    models_by_name = {}
    for m in data.get("models", []):
        name = m.get("name")
        if _is_non_empty_str(name):
            models_by_name[name] = m
            alias_of = m.get("alias_of")
            if alias_of is not None:
                alias_map[name] = alias_of

    for name, target in alias_map.items():
        model = models_by_name[name]

        if not _is_non_empty_str(target):
            errors.append(f"[{name}] alias_of must be a non-empty string")
            continue

        if target == name:
            errors.append(f"[{name}] alias_of self-reference is not allowed")

        if target not in model_names:
            errors.append(f"[{name}] alias_of '{target}' not found in seed")
            continue

        if model.get("claims"):
            errors.append(
                f"[{name}] alias_of set but claims is non-empty; alias models must declare no architectural claims"
            )
        if model.get("derives_from"):
            errors.append(
                f"[{name}] alias_of set but derives_from is non-empty; alias models must replace lineage via alias_of"
            )

        target_model = models_by_name.get(target)
        if target_model is not None and target_model.get("alias_of"):
            errors.append(
                f"[{name}] alias_of '{target}' points at another alias; alias_of must reference a real model with claims"
            )

        base_arxiv = target_model.get("arxiv_id") if target_model is not None else None
        own_arxiv = model.get("arxiv_id")
        if base_arxiv and own_arxiv and own_arxiv != base_arxiv:
            if ARXIV_RE.match(own_arxiv):
                errors.append(
                    f"[{name}] alias_of '{target}': arxiv_id '{own_arxiv}' is an arxiv ID but does not match base model arxiv_id '{base_arxiv}'; alias-specific identifiers must be non-arxiv (e.g. hf-* or org-* slug)"
                )

    visiting = set()
    resolved = set()
    cycle_nodes = set()

    def walk(node, stack):
        if node in resolved:
            return
        if node in stack:
            cycle_nodes.update(stack[stack.index(node):])
            cycle_nodes.add(node)
            return
        nxt = alias_map.get(node)
        if nxt is None:
            resolved.add(node)
            return
        stack.append(node)
        walk(nxt, stack)
        stack.pop()
        resolved.add(node)

    for node in alias_map:
        walk(node, [])

    for cyc in sorted(cycle_nodes):
        errors.append(f"[alias] cycle detected involving model: {cyc}")


def validate():
    with open(SEED_PATH) as f:
        data = json.load(f)

    errors = _schema_errors(data)

    paper_ids = set()
    for p in data["papers"]:
        arxiv_id = p.get("arxiv_id")
        if not _is_non_empty_str(arxiv_id):
            errors.append("[papers] paper missing non-empty arxiv_id")
            continue
        if arxiv_id in paper_ids:
            errors.append(f"[papers] duplicate arxiv_id: {arxiv_id}")
        paper_ids.add(arxiv_id)

    component_uids = {c["uid"] for c in data["components"]}
    claim_uids = set()
    model_names = set()

    for c in data["components"]:
        uid = c.get("uid")
        if not _is_non_empty_str(uid):
            errors.append("[components] component missing non-empty uid")

    for m in data["models"]:
        name = m.get("name")
        if not _is_non_empty_str(name):
            errors.append("[models] model missing non-empty name")
            continue
        if name in model_names:
            errors.append(f"[models] duplicate model name: {name}")
        model_names.add(name)

    _validate_aliases(data, model_names, errors)

    parent_map = {}
    model_claims = {}

    for model in data["models"]:
        model_name = model.get("name", "")

        if model.get("architecture") not in ALLOWED_ARCHITECTURE:
            errors.append(
                f"[{model_name}] architecture must be one of {sorted(ALLOWED_ARCHITECTURE)}"
            )

        if model.get("arxiv_id") not in paper_ids:
            errors.append(f"[{model_name}] model arxiv_id not in papers: {model.get('arxiv_id')}")

        parent_map[model_name] = []
        model_claims[model_name] = model.get("claims", [])

        for entry in model.get("derives_from", []):
            parent = entry["parent"] if isinstance(entry, dict) else entry
            if parent not in model_names:
                errors.append(f"[{model['name']}] derives_from unknown model: {parent}")
            if parent == model_name:
                errors.append(f"[{model['name']}] derives_from self-reference is not allowed")
            if isinstance(entry, dict) and not entry.get("reason"):
                errors.append(f"[{model['name']}] derives_from '{parent}' missing reason field")
            parent_map[model_name].append(parent)

        seen_benchmark_rows = set()
        protocol_phase_by_metric = {}

        for bp in model.get("benchmark_protocols", []):
            benchmark = bp.get("benchmark")
            shots = bp.get("shots")
            source = bp.get("source")
            harness = bp.get("harness")
            score = bp.get("score")

            if not _is_non_empty_str(benchmark):
                errors.append(f"[{model_name}] benchmark_protocol missing benchmark name")

            if not isinstance(shots, int) or shots < 0:
                errors.append(f"[{model_name}] benchmark_protocol '{benchmark}' invalid shots: {shots}")

            if harness not in ALLOWED_HARNESS:
                errors.append(
                    f"[{model_name}] benchmark_protocol '{benchmark}' invalid harness: {harness}"
                )

            if not _is_non_empty_str(source):
                errors.append(f"[{model_name}] benchmark_protocol '{benchmark}' missing source")

            if _is_non_empty_str(benchmark) and isinstance(shots, int) and harness in ALLOWED_HARNESS and _is_non_empty_str(source):
                row_key = (benchmark, shots, harness, source)
                if row_key in seen_benchmark_rows:
                    errors.append(
                        f"[{model_name}] duplicate benchmark_protocol row: benchmark={benchmark}, shots={shots}, harness={harness}, source={source}"
                    )
                seen_benchmark_rows.add(row_key)

                source_lower = source.lower()
                phase = "unknown"
                if "(base model)" in source_lower:
                    phase = "base"
                elif "(it model)" in source_lower:
                    phase = "it"

                metric_key = (benchmark, shots, harness)
                phases = protocol_phase_by_metric.setdefault(metric_key, set())
                if phase != "unknown":
                    phases.add(phase)

            if not isinstance(score, (int, float)) or not math.isfinite(score):
                errors.append(f"[{model_name}] benchmark_protocol '{benchmark}' score must be numeric")
            elif score < 0 or score > 3000:
                # Most benchmarks are percentage (0-100); multimodal MME/NoCaps/etc. use absolute scales up to ~2400.
                errors.append(
                    f"[{model_name}] benchmark_protocol '{benchmark}' score out of range [0, 3000]: {score}"
                )

        for (benchmark, shots, harness), phases in protocol_phase_by_metric.items():
            if "base" in phases and "it" in phases:
                errors.append(
                    f"[{model_name}] mixed Base/IT entries for same benchmark protocol: benchmark={benchmark}, shots={shots}, harness={harness}"
                )

        for claim in model.get("claims", []):
            uid = claim.get("uid", "")

            if not _is_non_empty_str(uid):
                errors.append(f"[{model_name}] claim missing non-empty uid")

            if uid in claim_uids:
                errors.append(f"[{model['name']}] duplicate claim uid: {uid}")
            claim_uids.add(uid)

            rel = claim.get("rel")
            if rel not in ALLOWED_REL:
                errors.append(f"[{model_name}][{uid}] invalid rel: {rel}")

            if claim.get("component_uid") not in component_uids:
                errors.append(f"[{model['name']}][{uid}] unknown component_uid: {claim.get('component_uid')}")

            arxiv = claim.get("arxiv_id", "")
            if arxiv != "TBD" and arxiv not in paper_ids:
                errors.append(f"[{model['name']}][{uid}] arxiv_id not in papers: {arxiv}")

            if not claim.get("section") or claim["section"] == "":
                errors.append(f"[{model['name']}][{uid}] missing section")

            if not claim.get("quote") or claim["quote"] == "":
                errors.append(f"[{model['name']}][{uid}] missing quote")

            if not _is_iso_date(claim.get("verified_at")):
                errors.append(
                    f"[{model_name}][{uid}] verified_at must be ISO date YYYY-MM-DD"
                )

            if not _is_non_empty_str(claim.get("verified_by")):
                errors.append(f"[{model_name}][{uid}] missing verified_by")
            elif claim.get("verified_by") not in ALLOWED_VERIFIED_BY:
                errors.append(
                    f"[{model_name}][{uid}] verified_by must be one of {sorted(ALLOWED_VERIFIED_BY)}"
                )
            elif claim.get("verified_by") not in VERIFIED_BY_CONFIDENCE:
                errors.append(f"[{model_name}][{uid}] verified_by missing confidence tier mapping")

    ancestor_map, cycles = _build_ancestor_map(parent_map)
    for cycle_node in sorted(set(cycles)):
        errors.append(f"[lineage] cycle detected involving model: {cycle_node}")

    for model_name, claims in model_claims.items():
        ancestor_models = ancestor_map.get(model_name, set())
        if not ancestor_models:
            continue

        introduced_in_ancestors = {}
        for anc in ancestor_models:
            for cl in model_claims.get(anc, []):
                if cl.get("rel") == "INTRODUCES":
                    comp = cl.get("component_uid")
                    introduced_in_ancestors.setdefault(comp, set()).add(anc)

        for claim in claims:
            if claim.get("rel") != "INTRODUCES":
                continue
            comp = claim.get("component_uid")
            if comp not in introduced_in_ancestors:
                continue

            uid = claim.get("uid", "")
            justification = str(claim.get("lineage_justification", "")).strip()
            if not justification:
                previous = ", ".join(sorted(introduced_in_ancestors[comp]))
                errors.append(
                    f"[{model_name}][{uid}] INTRODUCES '{comp}' already introduced by ancestor(s): {previous}; add lineage_justification"
                )

    if errors:
        print(f"VALIDATION FAILED — {len(errors)} error(s):\n")
        for e in errors:
            print(f"  {e}")
        sys.exit(1)
    else:
        print(f"OK — {len(data['models'])} models, {len(data['components'])} components, {len(claim_uids)} claims validated.")


if __name__ == "__main__":
    validate()
