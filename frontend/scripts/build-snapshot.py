#!/usr/bin/env python
"""Regenerate frontend/src/snapshot.json from the live KAIG seed.

The bundle contains the `atlas.py demo` output plus catalog reports that the
React frontend consumes when the live backend is unreachable.

Run from the repository root:

    python frontend/scripts/build-snapshot.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from atlas import (  # noqa: E402  (import-after-sys-path is intentional)
    claim_queue_report,
    component_catalog_report,
    demo_bundle,
    evidence_report,
    load_data,
    model_catalog_report,
    taxonomy_report,
)

OUT_PATH = ROOT / "frontend" / "src" / "snapshot.json"


def main() -> int:
    data = load_data()
    bundle = {
        "bundle_id": "kaig-offline-snapshot",
        "title": "KAIG Atlas Offline Snapshot",
        "demo": demo_bundle(data),
        "reports": {
            "/models?claimed_only=true&limit=20": model_catalog_report(
                data, claimed_only=True, limit=20
            ),
            "/models?limit=1000": model_catalog_report(
                data, claimed_only=False, limit=1000
            ),
            "/components?limit=20": component_catalog_report(data, limit=20),
            "/components?limit=1000": component_catalog_report(data, limit=1000),
            "/evidence?model=LLaMA-3&component=rope": evidence_report(
                data, model_name="LLaMA-3", component_uid="rope", limit=20
            ),
            "/taxonomy": taxonomy_report(),
            "/claims/queue": claim_queue_report(data),
        },
        "caveat": (
            "Generated from python scripts/atlas.py demo and catalog reports. "
            "Used as offline fallback when the live backend is unreachable."
        ),
    }
    OUT_PATH.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {OUT_PATH.relative_to(ROOT)} ({OUT_PATH.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
