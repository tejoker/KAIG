"""Build HuggingFace dataset Parquet files from seed/seed.json.

Reads `seed/seed.json` (the single source of truth) and flattens it into five
Parquet tables under `hf/data/`:

  - papers.parquet
  - components.parquet
  - models.parquet
  - claims.parquet
  - benchmark_protocols.parquet

The output is deterministic: running this script twice on the same input
produces byte-identical Parquet files (modulo Parquet's small non-deterministic
footer metadata, which we pin where possible).

Run:
    python scripts/build_hf_dataset.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
SEED_PATH = REPO_ROOT / "seed" / "seed.json"
OUT_DIR = REPO_ROOT / "hf" / "data"


def load_seed() -> dict[str, Any]:
    with SEED_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def _join_list(values: list[str] | None, sep: str = ";") -> str | None:
    if not values:
        return ""
    return sep.join(values)


def build_papers(seed: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for p in seed.get("papers", []):
        rows.append(
            {
                "arxiv_id": p.get("arxiv_id", ""),
                "title": p.get("title", ""),
                "year": p.get("year"),
                "authors": _join_list(p.get("authors", [])),
                "url": p.get("url", ""),
                "org": p.get("org", ""),
                "note": p.get("note", ""),
            }
        )
    df = pd.DataFrame(rows, columns=["arxiv_id", "title", "year", "authors", "url", "org", "note"])
    df = df.sort_values(by=["year", "arxiv_id"], kind="stable").reset_index(drop=True)
    return df


def build_components(seed: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for c in seed.get("components", []):
        rows.append(
            {
                "uid": c.get("uid", ""),
                "name": c.get("name", ""),
                "type": c.get("type", ""),
                "description": c.get("description", ""),
                "introduced_in": c.get("introduced_in", ""),
                "params": json.dumps(c.get("params", {}), sort_keys=True, ensure_ascii=False),
            }
        )
    df = pd.DataFrame(
        rows, columns=["uid", "name", "type", "description", "introduced_in", "params"]
    )
    df = df.sort_values(by=["type", "uid"], kind="stable").reset_index(drop=True)
    return df


def build_models(seed: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for m in seed.get("models", []):
        td = m.get("training_data") or {}
        derives_from = m.get("derives_from", []) or []
        rows.append(
            {
                "name": m.get("name", ""),
                "year": m.get("year"),
                "org": m.get("org", ""),
                "params_total_B": m.get("params_total_B"),
                "params_active_B": m.get("params_active_B"),
                "context_length": m.get("context_length"),
                "arxiv_id": m.get("arxiv_id", ""),
                "architecture": m.get("architecture", ""),
                "license": m.get("license", ""),
                "training_tokens_B": td.get("tokens_B"),
                "training_rlhf": td.get("rlhf"),
                "training_sources": _join_list(td.get("sources", [])),
                "derives_from": json.dumps(derives_from, sort_keys=True, ensure_ascii=False),
                "alias_of": m.get("alias_of", ""),
            }
        )
    df = pd.DataFrame(
        rows,
        columns=[
            "name",
            "year",
            "org",
            "params_total_B",
            "params_active_B",
            "context_length",
            "arxiv_id",
            "architecture",
            "license",
            "training_tokens_B",
            "training_rlhf",
            "training_sources",
            "derives_from",
            "alias_of",
        ],
    )
    df = df.sort_values(by=["year", "name"], kind="stable").reset_index(drop=True)
    return df


def build_claims(seed: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for m in seed.get("models", []):
        mname = m.get("name", "")
        for c in m.get("claims", []) or []:
            rows.append(
                {
                    "model_name": mname,
                    "uid": c.get("uid", ""),
                    "rel": c.get("rel", ""),
                    "component_uid": c.get("component_uid", ""),
                    "arxiv_id": c.get("arxiv_id", ""),
                    "section": c.get("section", ""),
                    "table": c.get("table", ""),
                    "quote": c.get("quote", ""),
                    "verified_at": c.get("verified_at", ""),
                    "verified_by": c.get("verified_by", ""),
                    "lineage_justification": c.get("lineage_justification", ""),
                }
            )
    df = pd.DataFrame(
        rows,
        columns=[
            "model_name",
            "uid",
            "rel",
            "component_uid",
            "arxiv_id",
            "section",
            "table",
            "quote",
            "verified_at",
            "verified_by",
            "lineage_justification",
        ],
    )
    df = df.sort_values(by=["model_name", "uid"], kind="stable").reset_index(drop=True)
    return df


def build_benchmark_protocols(seed: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for m in seed.get("models", []):
        mname = m.get("name", "")
        for b in m.get("benchmark_protocols", []) or []:
            rows.append(
                {
                    "model_name": mname,
                    "benchmark": b.get("benchmark", ""),
                    "shots": b.get("shots"),
                    "harness": b.get("harness", ""),
                    "source": b.get("source", ""),
                    "score": b.get("score"),
                    "provenance_confidence": b.get("provenance_confidence", ""),
                    "provenance_note": b.get("provenance_note", ""),
                }
            )
    df = pd.DataFrame(
        rows,
        columns=[
            "model_name",
            "benchmark",
            "shots",
            "harness",
            "source",
            "score",
            "provenance_confidence",
            "provenance_note",
        ],
    )
    df = df.sort_values(by=["model_name", "benchmark"], kind="stable").reset_index(drop=True)
    return df


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # pyarrow engine + snappy compression for HF Datasets compatibility.
    df.to_parquet(path, engine="pyarrow", compression="snappy", index=False)


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    if not SEED_PATH.exists():
        print(f"seed.json not found at {SEED_PATH}", file=sys.stderr)
        return 1

    seed = load_seed()

    builders = {
        "papers": build_papers,
        "components": build_components,
        "models": build_models,
        "claims": build_claims,
        "benchmark_protocols": build_benchmark_protocols,
    }

    counts: dict[str, int] = {}
    for name, fn in builders.items():
        df = fn(seed)
        out = OUT_DIR / f"{name}.parquet"
        write_parquet(df, out)
        counts[name] = len(df)
        print(f"wrote {out.relative_to(REPO_ROOT)}  rows={len(df)}  cols={list(df.columns)}")

    # Sanity assertions: counts must match seed.json fundamentals.
    expected_papers = len(seed.get("papers", []))
    expected_components = len(seed.get("components", []))
    expected_models = len(seed.get("models", []))
    expected_claims = sum(len(m.get("claims", []) or []) for m in seed.get("models", []))
    expected_bp = sum(
        len(m.get("benchmark_protocols", []) or []) for m in seed.get("models", [])
    )

    assert counts["papers"] == expected_papers, (counts["papers"], expected_papers)
    assert counts["components"] == expected_components, (counts["components"], expected_components)
    assert counts["models"] == expected_models, (counts["models"], expected_models)
    assert counts["claims"] == expected_claims, (counts["claims"], expected_claims)
    assert counts["benchmark_protocols"] == expected_bp, (counts["benchmark_protocols"], expected_bp)

    print(
        "ok: "
        f"papers={counts['papers']} "
        f"components={counts['components']} "
        f"models={counts['models']} "
        f"claims={counts['claims']} "
        f"benchmark_protocols={counts['benchmark_protocols']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
