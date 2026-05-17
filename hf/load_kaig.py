"""Load and preview the KAIG HuggingFace dataset.

Usage:
    python hf/load_kaig.py

By default this script loads from the published HuggingFace dataset
`tejoker/kaig`. If the dataset is not yet published or the publishing owner
is different, set KAIG_HF_REPO (for example `your-name/kaig`) or pass
`--local` to read the local Parquet files from `hf/data/`.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


DEFAULT_REPO = os.environ.get("KAIG_HF_REPO", "tejoker/kaig")
CONFIGS = ["models", "components", "papers", "claims", "benchmark_protocols"]


def _load_from_hub(repo: str) -> dict:
    from datasets import load_dataset

    out = {}
    for cfg in CONFIGS:
        out[cfg] = load_dataset(repo, cfg, split="train")
    return out


def _load_from_local() -> dict:
    """Fallback: read the Parquet files shipped under hf/data/."""
    import pandas as pd
    from datasets import Dataset

    here = Path(__file__).resolve().parent
    data_dir = here / "data"
    out = {}
    for cfg in CONFIGS:
        df = pd.read_parquet(data_dir / f"{cfg}.parquet")
        out[cfg] = Dataset.from_pandas(df, preserve_index=False)
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load + preview the KAIG dataset.")
    p.add_argument(
        "--local",
        action="store_true",
        help="Load from local hf/data/*.parquet instead of the HuggingFace Hub.",
    )
    p.add_argument(
        "--repo",
        default=DEFAULT_REPO,
        help=f"HuggingFace dataset repo id (default: {DEFAULT_REPO}).",
    )
    args = p.parse_args(argv)

    if args.local:
        ds = _load_from_local()
    else:
        try:
            ds = _load_from_hub(args.repo)
        except Exception as e:  # network failure, dataset not yet published, etc.
            print(f"hub load failed ({e!r}); falling back to local Parquet", file=sys.stderr)
            ds = _load_from_local()

    models = ds["models"]
    claims = ds["claims"]
    papers = ds["papers"]
    components = ds["components"]
    benchmarks = ds["benchmark_protocols"]

    print("config sizes:")
    for name, d in [
        ("models", models),
        ("components", components),
        ("papers", papers),
        ("claims", claims),
        ("benchmark_protocols", benchmarks),
    ]:
        print(f"  {name:<22} {len(d):>5} rows  cols={d.column_names}")

    # Example: every model that INTRODUCES grouped-query-attention
    import pandas as pd

    df = claims.to_pandas()
    gqa_intro = df[(df["rel"] == "INTRODUCES") & (df["component_uid"] == "grouped-query-attention")]
    print()
    print("INTRODUCES grouped-query-attention:")
    print(gqa_intro[["model_name", "section", "verified_by"]].to_string(index=False))

    # Example: every model that uses RoPE
    rope = df[df["component_uid"] == "rope"]
    print()
    print(f"models touching RoPE: {rope['model_name'].nunique()} ({len(rope)} claim rows)")
    print(rope[["model_name", "rel", "section"]].head(10).to_string(index=False))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
