"""
Regenerate demo/demo_data.json — the small embedded slice consumed by the
self-contained HTML one-pager at demo/index.html.

All values are derived structurally from seed/seed.json; no synthetic numbers.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED_PATH = ROOT / "seed" / "seed.json"
OUT_PATH = ROOT / "demo" / "demo_data.json"

# Curated set of "spine" models that the HTML demo references.
# Picked to span eras, orgs, and architectures: NeoX (RoPE origin), the LLaMA
# lineage, Mistral / Mixtral (SWA + MoE), DeepSeek-V2 (MLA), Gemma-2 (logit
# soft-capping), OLMo-2 (QK-norm + open data).
FEATURED = [
    "GPT-NeoX-20B",
    "LLaMA-1",
    "LLaMA-2",
    "Mistral-7B",
    "Mixtral-8x7B",
    "LLaMA-3",
    "Gemma-2",
    "DeepSeek-V2",
    "OLMo-2-13B",
]


def _claim_slim(cl: dict, model: dict, comp_by_uid: dict, paper_by_id: dict) -> dict:
    c = comp_by_uid.get(cl["component_uid"], {})
    p = paper_by_id.get(cl["arxiv_id"], {})
    return {
        "model": model["name"],
        "year": model["year"],
        "org": model["org"],
        "rel": cl["rel"],
        "component_uid": cl["component_uid"],
        "component_name": c.get("name", cl["component_uid"]),
        "component_type": c.get("type", ""),
        "arxiv_id": cl["arxiv_id"],
        "section": cl.get("section", ""),
        "quote": cl.get("quote", ""),
        "verified_at": cl.get("verified_at", ""),
        "verified_by": cl.get("verified_by", ""),
        "paper_title": p.get("title", ""),
        "paper_url": p.get("url", f"https://arxiv.org/abs/{cl['arxiv_id']}"),
    }


def build() -> dict:
    seed = json.loads(SEED_PATH.read_text())
    comp_by_uid = {c["uid"]: c for c in seed["components"]}
    paper_by_id = {p["arxiv_id"]: p for p in seed["papers"]}

    featured_models: list[dict] = []
    featured_claims: list[dict] = []
    for m in seed["models"]:
        if m["name"] not in FEATURED:
            continue
        featured_models.append({
            "name": m["name"],
            "year": m["year"],
            "org": m["org"],
            "params_total_B": m.get("params_total_B"),
            "params_active_B": m.get("params_active_B"),
            "context_length": m.get("context_length"),
            "arxiv_id": m["arxiv_id"],
            "architecture": m["architecture"],
            "license": m.get("license", ""),
            "derives_from": [
                (d["parent"] if isinstance(d, dict) else d)
                for d in m.get("derives_from", [])
            ],
        })
        for cl in m.get("claims", []):
            featured_claims.append(_claim_slim(cl, m, comp_by_uid, paper_by_id))

    # Recurrence: count distinct organizations adopting each component.
    # Drawn from the FULL seed so the headline numbers are honest.
    comp_orgs: dict[str, set[str]] = defaultdict(set)
    comp_models: dict[str, list[dict]] = defaultdict(list)
    for m in seed["models"]:
        for cl in m.get("claims", []):
            if cl["rel"] in ("INTRODUCES", "REUSES", "MODIFIES"):
                comp_orgs[cl["component_uid"]].add(m["org"])
                comp_models[cl["component_uid"]].append({
                    "model": m["name"],
                    "year": m["year"],
                    "org": m["org"],
                    "rel": cl["rel"],
                })

    recurrence: list[dict] = []
    for uid, orgs in comp_orgs.items():
        if len(orgs) < 5:
            continue
        c = comp_by_uid.get(uid, {})
        recurrence.append({
            "component_uid": uid,
            "component_name": c.get("name", uid),
            "component_type": c.get("type", ""),
            "independent_orgs": len(orgs),
            "orgs": sorted(orgs),
            "n_models": len(comp_models[uid]),
        })
    recurrence.sort(key=lambda r: (-r["independent_orgs"], r["component_name"]))

    rope_diffusion = sorted(
        comp_models["rope"], key=lambda r: (r["year"], r["model"]),
    )

    # Derive LLaMA-2 -> LLaMA-3 diff structurally (same logic as atlas compare,
    # but standalone so the demo has no runtime dependency on atlas.py).
    by_uid_l2 = {c["component_uid"]: c for c in featured_claims if c["model"] == "LLaMA-2"}
    by_uid_l3 = {c["component_uid"]: c for c in featured_claims if c["model"] == "LLaMA-3"}
    added = [c for uid, c in by_uid_l3.items() if uid not in by_uid_l2]
    removed = [c for uid, c in by_uid_l2.items() if uid not in by_uid_l3]
    relation_changed = [
        {"base": by_uid_l2[uid], "target": by_uid_l3[uid]}
        for uid in by_uid_l3
        if uid in by_uid_l2 and by_uid_l2[uid]["rel"] != by_uid_l3[uid]["rel"]
    ]

    return {
        "meta": {
            "total_models": len(seed["models"]),
            "total_claims": sum(len(m.get("claims", [])) for m in seed["models"]),
            "total_components": len(seed["components"]),
            "total_papers": len(seed["papers"]),
            "generated_from": "seed/seed.json",
        },
        "featured_models": featured_models,
        "featured_claims": featured_claims,
        "recurrence": recurrence,
        "rope_diffusion": rope_diffusion,
        "llama2_to_llama3": {
            "base": "LLaMA-2",
            "target": "LLaMA-3",
            "added": added,
            "removed": removed,
            "relation_changed": relation_changed,
        },
    }


def main() -> None:
    bundle = build()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(bundle, indent=2))
    print(f"wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")
    print(
        f"  featured_models={len(bundle['featured_models'])} "
        f"featured_claims={len(bundle['featured_claims'])} "
        f"recurrence={len(bundle['recurrence'])} "
        f"rope_diffusion={len(bundle['rope_diffusion'])}"
    )


if __name__ == "__main__":
    main()
