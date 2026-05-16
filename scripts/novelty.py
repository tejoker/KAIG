"""
KAIG novelty / diff analysis.

For each model in seed/seed.json, compute what is genuinely new versus
what is inherited from its ancestor chain via ``derives_from``.

A claim is broken down into one of five buckets:

  * INTRODUCES    -- model claims a component not claimed by any ancestor.
  * MODIFIES      -- model modifies an inherited component.
  * REMOVES       -- model drops an inherited component.
  * REUSES_NEW    -- REUSES of a component first claimed at this node
                     (effective adoption: ancestors never touched it).
  * CARRIED       -- REUSES of a component every ancestor in the chain
                     also claimed (pure inheritance, no delta).

A model is "architecturally novel" if it has at least one INTRODUCES,
MODIFIES, or REMOVES claim. Everything else is a candidate for an
``alias_of`` pointer.

Usage:
    python scripts/novelty.py                      # readable stdout
    python scripts/novelty.py --format markdown    # NOVELTY.md report
    python scripts/novelty.py --model LLaMA-3      # single-model deep view
    python scripts/novelty.py --novel-only         # only novel models

Output is deterministic for a given seed file.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable

SEED_PATH = Path(__file__).resolve().parent.parent / "seed" / "seed.json"


# ---------------------------------------------------------------------------
# Data loading and ancestor resolution
# ---------------------------------------------------------------------------


class CycleError(RuntimeError):
    """Raised when ``derives_from`` contains a cycle reachable from a model."""


def load_seed(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _parents(model: dict) -> list[str]:
    out: list[str] = []
    for entry in model.get("derives_from") or []:
        if isinstance(entry, dict):
            parent = entry.get("parent")
        else:
            parent = entry
        if parent:
            out.append(parent)
    return out


def ancestors(name: str, models_by_name: dict[str, dict]) -> list[str]:
    """BFS through ``derives_from`` returning ancestor names in BFS order.

    The starting model itself is excluded. Raises :class:`CycleError`
    if a cycle is detected before reaching a fixed point.
    """
    if name not in models_by_name:
        return []

    seen: set[str] = set()
    order: list[str] = []
    on_stack: set[str] = {name}

    queue: deque[tuple[str, tuple[str, ...]]] = deque()
    queue.append((name, (name,)))

    while queue:
        current, path = queue.popleft()
        for parent in _parents(models_by_name.get(current, {})):
            if parent in path:
                cycle = " -> ".join(list(path) + [parent])
                raise CycleError(f"derives_from cycle: {cycle}")
            if parent not in models_by_name:
                # Unknown parent name -- skip but do not crash.
                continue
            if parent in seen:
                continue
            seen.add(parent)
            order.append(parent)
            queue.append((parent, path + (parent,)))
        on_stack.discard(current)
    return order


# ---------------------------------------------------------------------------
# Novelty computation
# ---------------------------------------------------------------------------


@dataclass
class Novelty:
    name: str
    year: int
    org: str
    parents: list[str]
    introduces: list[str] = field(default_factory=list)
    modifies: list[str] = field(default_factory=list)
    removes: list[str] = field(default_factory=list)
    reuses_new: list[str] = field(default_factory=list)
    carried: list[str] = field(default_factory=list)
    ancestor_chain: list[str] = field(default_factory=list)
    total_claims: int = 0

    @property
    def is_novel(self) -> bool:
        return bool(self.introduces or self.modifies or self.removes)

    @property
    def delta_count(self) -> int:
        return len(self.introduces) + len(self.modifies) + len(self.removes)


def _claims_by_rel(model: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {
        "INTRODUCES": [],
        "MODIFIES": [],
        "REMOVES": [],
        "REUSES": [],
    }
    for claim in model.get("claims") or []:
        rel = claim.get("rel")
        comp = claim.get("component_uid")
        if rel in out and comp:
            out[rel].append(comp)
    return out


def _inherited_components(
    chain: Iterable[str], models_by_name: dict[str, dict]
) -> set[str]:
    """Components that any ancestor claims under REUSES/INTRODUCES/MODIFIES
    minus those any ancestor REMOVES.

    The minus is intentionally a flat union of REMOVES across ancestors:
    if any ancestor in the chain dropped a component and no later ancestor
    re-introduced it, we treat it as not inherited. We approximate by
    walking the chain from oldest to newest and folding in deltas.
    """
    # Walk oldest -> newest. ``chain`` from ``ancestors`` is BFS from the
    # model, so reverse and dedupe-preserving-order doesn't quite give a
    # topological order across a DAG with multi-parents. We use year as
    # the tiebreaker since seed years are present.
    ordered = sorted(
        (a for a in chain if a in models_by_name),
        key=lambda a: (models_by_name[a].get("year") or 0, a),
    )

    state: set[str] = set()
    for anc in ordered:
        by_rel = _claims_by_rel(models_by_name[anc])
        for comp in by_rel["INTRODUCES"]:
            state.add(comp)
        for comp in by_rel["MODIFIES"]:
            state.add(comp)
        for comp in by_rel["REUSES"]:
            state.add(comp)
        for comp in by_rel["REMOVES"]:
            state.discard(comp)
    return state


def compute_novelty(model: dict, models_by_name: dict[str, dict]) -> Novelty:
    name = model["name"]
    chain = ancestors(name, models_by_name)
    inherited = _inherited_components(chain, models_by_name)
    by_rel = _claims_by_rel(model)

    introduces = sorted(set(by_rel["INTRODUCES"]))
    modifies = sorted(set(by_rel["MODIFIES"]))
    removes = sorted(set(by_rel["REMOVES"]))

    reuses_new: list[str] = []
    carried: list[str] = []
    for comp in sorted(set(by_rel["REUSES"])):
        if comp in inherited:
            carried.append(comp)
        else:
            reuses_new.append(comp)

    return Novelty(
        name=name,
        year=int(model.get("year") or 0),
        org=model.get("org", ""),
        parents=_parents(model),
        introduces=introduces,
        modifies=modifies,
        removes=removes,
        reuses_new=reuses_new,
        carried=carried,
        ancestor_chain=chain,
        total_claims=len(model.get("claims") or []),
    )


def compute_all(data: dict) -> list[Novelty]:
    models_by_name = {m["name"]: m for m in data["models"]}
    results = [compute_novelty(m, models_by_name) for m in data["models"]]
    results.sort(key=lambda n: (n.year, n.name))
    return results


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _fmt_list(items: list[str]) -> str:
    return ", ".join(items) if items else "(none)"


def render_text(results: list[Novelty], novel_only: bool = False) -> str:
    lines: list[str] = []
    for nov in results:
        if novel_only and not nov.is_novel:
            continue
        header = f"{nov.name} ({nov.year}) -- {nov.org or 'unknown org'}"
        lines.append(header)
        lines.append("-" * len(header))
        if nov.parents:
            lines.append(f"  parents: {', '.join(nov.parents)}")
        else:
            lines.append("  parents: (root)")
        lines.append(f"  ancestor chain depth: {len(nov.ancestor_chain)}")
        lines.append(f"  INTRODUCES ({len(nov.introduces)}): {_fmt_list(nov.introduces)}")
        lines.append(f"  MODIFIES   ({len(nov.modifies)}): {_fmt_list(nov.modifies)}")
        lines.append(f"  REMOVES    ({len(nov.removes)}): {_fmt_list(nov.removes)}")
        lines.append(f"  REUSES new ({len(nov.reuses_new)}): {_fmt_list(nov.reuses_new)}")
        lines.append(f"  CARRIED    ({len(nov.carried)}): {_fmt_list(nov.carried)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_single(nov: Novelty) -> str:
    lines: list[str] = []
    lines.append(f"{nov.name} ({nov.year}) -- {nov.org or 'unknown org'}")
    lines.append("=" * (len(nov.name) + 20))
    lines.append("")
    lines.append(f"parents       : {', '.join(nov.parents) if nov.parents else '(root)'}")
    lines.append(f"ancestor chain: {' <- '.join(nov.ancestor_chain) if nov.ancestor_chain else '(none)'}")
    lines.append(f"total claims  : {nov.total_claims}")
    lines.append(f"novel         : {'yes' if nov.is_novel else 'no'}")
    lines.append("")
    lines.append(f"INTRODUCES ({len(nov.introduces)}):")
    for c in nov.introduces:
        lines.append(f"  + {c}")
    lines.append("")
    lines.append(f"MODIFIES ({len(nov.modifies)}):")
    for c in nov.modifies:
        lines.append(f"  ~ {c}")
    lines.append("")
    lines.append(f"REMOVES ({len(nov.removes)}):")
    for c in nov.removes:
        lines.append(f"  - {c}")
    lines.append("")
    lines.append(f"REUSES (new at this node) ({len(nov.reuses_new)}):")
    for c in nov.reuses_new:
        lines.append(f"  * {c}")
    lines.append("")
    lines.append(f"REUSES (carried from ancestors) ({len(nov.carried)}):")
    for c in nov.carried:
        lines.append(f"  = {c}")
    return "\n".join(lines) + "\n"


def render_markdown(results: list[Novelty], data: dict) -> str:
    total_claims = sum(len(m.get("claims") or []) for m in data["models"])
    model_count = len(data["models"])

    aliases_by_name = {
        m["name"]: m["alias_of"]
        for m in data["models"]
        if m.get("alias_of")
    }
    novel = [n for n in results if n.is_novel and n.name not in aliases_by_name]
    aliased = [n for n in results if n.name in aliases_by_name]
    reuse_only = [
        n for n in results
        if not n.is_novel and n.name not in aliases_by_name
    ]

    lines: list[str] = []
    lines.append("# KAIG Novelty Report")
    lines.append("")
    lines.append(
        "Auto-generated from `seed/seed.json`. "
        "Regenerate with: `python scripts/novelty.py --format markdown > NOVELTY.md`."
    )
    lines.append("")
    lines.append(
        f"Last generated: {date.today().isoformat()}. "
        f"{model_count} models / {total_claims} claims."
    )
    lines.append("")
    lines.append("Bucket definitions:")
    lines.append("")
    lines.append("- **INTRODUCES** -- component first claimed by this model.")
    lines.append("- **MODIFIES** -- inherited component changed at this node.")
    lines.append("- **REMOVES** -- inherited component dropped at this node.")
    lines.append("- **REUSES (new)** -- REUSES of a component no ancestor claimed; effective adoption.")
    lines.append("- **REUSES (carried)** -- REUSES of a component every ancestor in the chain already had.")
    lines.append("")
    lines.append(
        f"Architecturally novel models: **{len(novel)}**. "
        f"Reuse-only (alias candidates): **{len(reuse_only)}**. "
        f"Already aliased: **{len(aliased)}**."
    )
    lines.append("")

    lines.append("## Architecturally novel models (INTRODUCES/MODIFIES/REMOVES present)")
    lines.append("")
    for nov in novel:
        title = f"### {nov.name} ({nov.year})"
        if nov.org:
            title += f" -- {nov.org}"
        lines.append(title)
        if nov.parents:
            lines.append(f"- parents: {', '.join(nov.parents)}")
        else:
            lines.append("- parents: (root)")
        if nov.introduces:
            lines.append(f"- INTRODUCES: {', '.join(nov.introduces)}")
        if nov.modifies:
            lines.append(f"- MODIFIES: {', '.join(nov.modifies)}")
        if nov.removes:
            lines.append(f"- REMOVES: {', '.join(nov.removes)}")
        if nov.reuses_new:
            lines.append(f"- REUSES (new): {', '.join(nov.reuses_new)}")
        if nov.carried:
            lines.append(f"- REUSES (carried): {', '.join(nov.carried)}")
        lines.append("")

    if aliased:
        lines.append("## Already aliased (alias_of pointer set)")
        lines.append("")
        lines.append(
            "These models declare no independent architectural delta and point at a "
            "base model via `alias_of`. They appear here for reference but do not appear "
            "in the architecturally-novel or alias-candidate lists below."
        )
        lines.append("")
        for nov in sorted(aliased, key=lambda n: (n.year, n.name)):
            target = aliases_by_name[nov.name]
            lines.append(f"- {nov.name} -> alias_of {target}")
        lines.append("")

    lines.append("## Reuse-only models (alias candidates)")
    lines.append("")
    lines.append(
        "These models inherit everything from their parent with no "
        "INTRODUCES/MODIFIES/REMOVES. Consider replacing with an "
        "`alias_of` pointer or documenting why the separate node exists "
        "(weights differ, fine-tune, scaled variant)."
    )
    lines.append("")

    for nov in sorted(reuse_only, key=lambda n: (n.year, n.name)):
        parent_str = ", ".join(nov.parents) if nov.parents else "(no parent)"
        carried_n = len(nov.carried)
        new_n = len(nov.reuses_new)
        reuses_n = carried_n + new_n
        noun = "REUSES claim" if reuses_n == 1 else "REUSES claims"
        if carried_n and not new_n:
            tail = f"{reuses_n} {noun} all carried forward"
        elif new_n and not carried_n:
            tail = f"{reuses_n} {noun}, none inherited from parent"
        elif reuses_n == 0:
            tail = "no claims"
        else:
            tail = f"{reuses_n} {noun} ({carried_n} carried, {new_n} new at this node)"
        lines.append(f"- {nov.name} -> {parent_str} ({tail})")
    lines.append("")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="KAIG novelty / diff analysis across seed/seed.json.",
    )
    p.add_argument(
        "--format",
        choices=("text", "markdown"),
        default="text",
        help="Output format (default: text).",
    )
    p.add_argument(
        "--model",
        help="Print the deep novelty view for a single model and exit.",
    )
    p.add_argument(
        "--novel-only",
        action="store_true",
        help="In text mode, only print models with INTRODUCES/MODIFIES/REMOVES.",
    )
    p.add_argument(
        "--seed",
        type=Path,
        default=SEED_PATH,
        help="Path to seed.json (default: repo seed).",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        data = load_seed(args.seed)
    except FileNotFoundError as exc:
        print(f"error: seed file not found: {exc}", file=sys.stderr)
        return 2

    models_by_name = {m["name"]: m for m in data["models"]}

    try:
        if args.model:
            if args.model not in models_by_name:
                print(f"error: model not found: {args.model}", file=sys.stderr)
                return 2
            nov = compute_novelty(models_by_name[args.model], models_by_name)
            sys.stdout.write(render_single(nov))
            return 0

        results = compute_all(data)

        if args.format == "markdown":
            sys.stdout.write(render_markdown(results, data))
        else:
            sys.stdout.write(render_text(results, novel_only=args.novel_only))
        return 0
    except CycleError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
