"""
KAIG graph layer.
Loads seed.json into a NetworkX DiGraph and exposes traversal queries.

Usage:
    python scripts/graph.py <query> [--from <model>] [--to <model>] [--component <uid>] [--top N]

Available queries:
    shortest_path       Shortest innovation path between two models
    adoption_velocity   How fast a component spread (models/year)
    component_centrality  Most connected components by in-degree
    lineage_tree        Full ancestor DAG of a model (text tree)
    innovation_hubs     Models that introduced the most components
    descendants         All models derived from a given model
    branches            Git-like model family branches by organization
    release_diff        Claim-level diff for one model release
    shared_core         Widely adopted components that were never removed
    release_summary     Parents, diffs, and benchmarks for one release
    export_dot          Export full graph as DOT format (stdout)
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import networkx as nx

SEED_PATH = Path(__file__).parent.parent / "seed" / "seed.json"


def build_graph(data: dict) -> tuple[nx.DiGraph, dict, dict]:
    """Returns (G, models_by_name, components_by_uid)."""
    G = nx.DiGraph()

    models_by_name = {m["name"]: m for m in data["models"]}
    components_by_uid = {c["uid"]: c for c in data["components"]}

    for m in data["models"]:
        G.add_node(m["name"], **{
            "year": m["year"],
            "org": m["org"],
            "architecture": m["architecture"],
            "params_total_B": m.get("params_total_B"),
            "params_active_B": m.get("params_active_B"),
        })

    for m in data["models"]:
        for entry in m.get("derives_from", []):
            parent = entry["parent"] if isinstance(entry, dict) else entry
            reason = entry.get("reason", "") if isinstance(entry, dict) else ""
            if parent in models_by_name:
                G.add_edge(parent, m["name"], reason=reason)

    return G, models_by_name, components_by_uid


def shortest_path(G: nx.DiGraph, src: str, dst: str) -> str:
    if src not in G:
        return f"Model not found: {src}"
    if dst not in G:
        return f"Model not found: {dst}"
    try:
        path = nx.shortest_path(G, src, dst)
    except nx.NetworkXNoPath:
        return f"No path from {src} to {dst}"

    lines = []
    for i, node in enumerate(path):
        prefix = "  " * i
        year = G.nodes[node].get("year", "?")
        if i < len(path) - 1:
            reason = G.edges[node, path[i + 1]].get("reason", "")
            lines.append(f"{prefix}{node} ({year})")
            lines.append(f"{prefix}  -> [{reason}]")
        else:
            lines.append(f"{prefix}{node} ({year})")

    lines.append(f"\nHops: {len(path) - 1}")
    return "\n".join(lines)


def adoption_velocity(data: dict, component_uid: str) -> str:
    components_by_uid = {c["uid"]: c for c in data["components"]}
    if component_uid not in components_by_uid:
        return f"Unknown component: {component_uid}"

    comp = components_by_uid[component_uid]
    adopters = []
    for m in data["models"]:
        for cl in m.get("claims", []):
            if cl["component_uid"] == component_uid and cl["rel"] in ("INTRODUCES", "REUSES", "MODIFIES"):
                adopters.append((m["year"], m["name"], cl["rel"]))

    if not adopters:
        return f"No adoption data for: {component_uid}"

    adopters.sort()
    first_year = adopters[0][0]
    last_year = adopters[-1][0]
    year_span = max(last_year - first_year, 1)
    velocity = round(len(adopters) / year_span, 2)

    lines = [f"Component: {comp['name']} ({component_uid})"]
    lines.append(f"Type: {comp['type']}")
    lines.append(f"Total adopters: {len(adopters)}")
    lines.append(f"Span: {first_year}–{last_year} ({year_span} years)")
    lines.append(f"Velocity: {velocity} models/year\n")
    lines.append(f"{'Year':<6} {'Model':<30} {'Rel'}")
    lines.append("-" * 50)
    for year, name, rel in adopters:
        lines.append(f"{year:<6} {name:<30} {rel}")
    return "\n".join(lines)


def component_centrality(data: dict, top: int = 15) -> str:
    counter = defaultdict(lambda: {"name": "", "type": "", "count": 0, "models": []})
    components_by_uid = {c["uid"]: c for c in data["components"]}

    for m in data["models"]:
        for cl in m.get("claims", []):
            uid = cl["component_uid"]
            if uid in components_by_uid:
                counter[uid]["name"] = components_by_uid[uid]["name"]
                counter[uid]["type"] = components_by_uid[uid]["type"]
                counter[uid]["count"] += 1
                counter[uid]["models"].append(m["name"])

    ranked = sorted(counter.items(), key=lambda x: x[1]["count"], reverse=True)[:top]

    lines = [f"{'Rank':<5} {'Component':<30} {'Type':<12} {'N models'}"]
    lines.append("-" * 62)
    for i, (uid, info) in enumerate(ranked, 1):
        lines.append(f"{i:<5} {info['name']:<30} {info['type']:<12} {info['count']}")
    return "\n".join(lines)


def lineage_tree(G: nx.DiGraph, model: str, indent: int = 0, visited: set = None) -> str:
    if visited is None:
        visited = set()
    if model not in G:
        return f"Model not found: {model}"

    year = G.nodes[model].get("year", "?")
    prefix = "  " * indent
    lines = [f"{prefix}{model} ({year})"]
    visited.add(model)

    for parent in G.predecessors(model):
        if parent not in visited:
            reason = G.edges[parent, model].get("reason", "")
            if reason:
                lines.append(f"{prefix}  [from {parent}: {reason}]")
            sub = lineage_tree(G, parent, indent + 2, visited)
            lines.append(sub)

    return "\n".join(lines)


def innovation_hubs(data: dict, top: int = 15) -> str:
    counter = {}
    for m in data["models"]:
        count = sum(1 for cl in m.get("claims", []) if cl["rel"] == "INTRODUCES")
        counter[m["name"]] = (count, m["year"], m["org"])

    ranked = sorted(counter.items(), key=lambda x: x[1][0], reverse=True)[:top]

    lines = [f"{'Model':<30} {'Org':<20} {'Year':<6} {'Components Introduced'}"]
    lines.append("-" * 75)
    for name, (count, year, org) in ranked:
        lines.append(f"{name:<30} {org:<20} {year:<6} {count}")
    return "\n".join(lines)


def descendants(G: nx.DiGraph, model: str) -> str:
    if model not in G:
        return f"Model not found: {model}"

    desc = list(nx.descendants(G, model))
    if not desc:
        return f"No descendants found for: {model}"

    desc_with_year = sorted(
        [(d, G.nodes[d].get("year", 9999)) for d in desc],
        key=lambda x: x[1]
    )

    lines = [f"Descendants of {model} ({len(desc)} total):\n"]
    lines.append(f"{'Model':<30} {'Year'}")
    lines.append("-" * 40)
    for name, year in desc_with_year:
        lines.append(f"{name:<30} {year}")
    return "\n".join(lines)


def branches(data: dict) -> str:
    by_org = defaultdict(list)
    for model in data["models"]:
        by_org[model["org"]].append(model)

    lines = ["Model Family Branches\n"]
    for org, models in sorted(by_org.items(), key=lambda item: item[0].lower()):
        releases = sorted(models, key=lambda model: (model["year"], model["name"]))
        claimed = sum(1 for model in releases if model.get("claims"))
        lines.append(f"{org} ({len(releases)} releases, {claimed} with claims)")
        for model in releases:
            parents = ", ".join(entry["parent"] for entry in model.get("derives_from", []))
            suffix = f" <- {parents}" if parents else ""
            claim_count = len(model.get("claims", []))
            bench_count = len(model.get("benchmark_protocols", []))
            lines.append(
                f"  {model['year']} {model['name']} "
                f"[claims={claim_count}, benchmarks={bench_count}]{suffix}"
            )
        lines.append("")
    return "\n".join(lines).rstrip()


def release_diff(data: dict, model_name: str) -> str:
    components_by_uid = {c["uid"]: c for c in data["components"]}
    model = next((m for m in data["models"] if m["name"] == model_name), None)
    if model is None:
        return f"Model not found: {model_name}"

    claims = model.get("claims", [])
    if not claims:
        return f"No claims found for: {model_name}"

    lines = [f"Release diff: {model_name} ({model['year']})\n"]
    for rel in ("INTRODUCES", "MODIFIES", "REMOVES", "REUSES"):
        rel_claims = [claim for claim in claims if claim["rel"] == rel]
        if not rel_claims:
            continue
        lines.append(rel)
        for claim in sorted(rel_claims, key=lambda item: item["component_uid"]):
            component = components_by_uid.get(claim["component_uid"], {})
            name = component.get("name", claim["component_uid"])
            ctype = component.get("type", "?")
            lines.append(
                f"  - {name} ({ctype}) [{claim['section']}; {claim['verified_by']}]"
            )
        lines.append("")
    return "\n".join(lines).rstrip()


def shared_core(data: dict, min_orgs: int = 8) -> str:
    components_by_uid = {c["uid"]: c for c in data["components"]}
    adopters = defaultdict(lambda: {"orgs": set(), "models": set(), "first_year": 9999})
    removed = set()

    for model in data["models"]:
        for claim in model.get("claims", []):
            uid = claim["component_uid"]
            if claim["rel"] == "REMOVES":
                removed.add(uid)
                continue
            if claim["rel"] in {"INTRODUCES", "REUSES", "MODIFIES"}:
                adopters[uid]["orgs"].add(model["org"])
                adopters[uid]["models"].add(model["name"])
                adopters[uid]["first_year"] = min(adopters[uid]["first_year"], model["year"])

    rows = []
    for uid, info in adopters.items():
        if uid in removed or len(info["orgs"]) < min_orgs:
            continue
        component = components_by_uid.get(uid, {})
        rows.append(
            (
                len(info["orgs"]),
                len(info["models"]),
                info["first_year"],
                component.get("name", uid),
                component.get("type", "?"),
            )
        )

    rows.sort(key=lambda row: (-row[0], -row[1], row[2], row[3]))
    lines = [f"Shared Core (>= {min_orgs} orgs, never removed)\n"]
    lines.append(f"{'Component':<30} {'Type':<12} {'Orgs':<5} {'Models':<6} {'First'}")
    lines.append("-" * 62)
    for n_orgs, n_models, first_year, name, ctype in rows:
        lines.append(f"{name:<30} {ctype:<12} {n_orgs:<5} {n_models:<6} {first_year}")
    return "\n".join(lines)


def release_summary(data: dict, model_name: str) -> str:
    model = next((m for m in data["models"] if m["name"] == model_name), None)
    if model is None:
        return f"Model not found: {model_name}"

    lines = [f"{model['name']} ({model['year']})"]
    lines.append(f"Org: {model['org']}")
    lines.append(f"Architecture: {model['architecture']}")
    lines.append(
        f"Params: total={model.get('params_total_B')}B active={model.get('params_active_B')}B"
    )
    lines.append(f"Context: {model.get('context_length')}")
    lines.append(f"Paper/source id: {model.get('arxiv_id')}")

    parents = model.get("derives_from", [])
    lines.append("\nParents")
    if parents:
        for entry in parents:
            lines.append(f"  - {entry['parent']}: {entry['reason']}")
    else:
        lines.append("  - none")

    claim_counts = defaultdict(int)
    for claim in model.get("claims", []):
        claim_counts[claim["rel"]] += 1
    lines.append("\nDiff counts")
    if claim_counts:
        for rel in ("INTRODUCES", "MODIFIES", "REMOVES", "REUSES"):
            if claim_counts.get(rel):
                lines.append(f"  - {rel}: {claim_counts[rel]}")
    else:
        lines.append("  - no claims")

    benchmarks = model.get("benchmark_protocols", [])
    lines.append("\nBenchmarks")
    if benchmarks:
        for row in sorted(benchmarks, key=lambda item: (item["benchmark"], item["shots"])):
            lines.append(
                f"  - {row['benchmark']} {row['score']} "
                f"({row['shots']}-shot, {row['harness']}, {row['source']})"
            )
    else:
        lines.append("  - no benchmark rows")

    return "\n".join(lines)


def export_dot(G: nx.DiGraph) -> str:
    lines = ["digraph KAIG {", '    rankdir=LR;', '    node [shape=box fontname="Helvetica"];']
    for node, attrs in G.nodes(data=True):
        year = attrs.get("year", "")
        org = attrs.get("org", "")
        label = f"{node}\\n{org} {year}"
        lines.append(f'    "{node}" [label="{label}"];')
    for src, dst, attrs in G.edges(data=True):
        reason = attrs.get("reason", "").replace('"', "'")[:50]
        lines.append(f'    "{src}" -> "{dst}" [label="{reason}"];')
    lines.append("}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="KAIG graph layer")
    parser.add_argument("query", choices=[
        "shortest_path", "adoption_velocity", "component_centrality",
        "lineage_tree", "innovation_hubs", "descendants", "branches",
        "release_diff", "shared_core", "release_summary", "export_dot",
    ])
    parser.add_argument("--from", dest="src", default="Transformer")
    parser.add_argument("--to", dest="dst", default="DeepSeek-V3")
    parser.add_argument("--model", default="LLaMA-3")
    parser.add_argument("--component", default="rope")
    parser.add_argument("--top", type=int, default=15)
    parser.add_argument("--min-orgs", type=int, default=8)
    args = parser.parse_args()

    data = json.loads(SEED_PATH.read_text())
    G, _, _ = build_graph(data)

    dispatch = {
        "shortest_path": lambda: shortest_path(G, args.src, args.dst),
        "adoption_velocity": lambda: adoption_velocity(data, args.component),
        "component_centrality": lambda: component_centrality(data, args.top),
        "lineage_tree": lambda: lineage_tree(G, args.model),
        "innovation_hubs": lambda: innovation_hubs(data, args.top),
        "descendants": lambda: descendants(G, args.model),
        "branches": lambda: branches(data),
        "release_diff": lambda: release_diff(data, args.model),
        "shared_core": lambda: shared_core(data, args.min_orgs),
        "release_summary": lambda: release_summary(data, args.model),
        "export_dot": lambda: export_dot(G),
    }

    print(dispatch[args.query]())


if __name__ == "__main__":
    main()
