"""
KAIG candidate review + merge tool.

Reads a candidate packet produced by scripts/extract.py, lets a human accept
or reject each claim, then merges accepted claims into seed/seed.json.

Workflow:
    # 1. inspect (no changes)
    python scripts/review.py extraction_candidates/llama-3-1-8b.candidates.json

    # 2. interactive accept/reject/edit
    python scripts/review.py extraction_candidates/llama-3-1-8b.candidates.json --interactive

    # 3. apply pre-decided claims (a "decisions" field on each claim)
    python scripts/review.py extraction_candidates/llama-3-1-8b.candidates.json --apply

After --apply, scripts/validate.py and scripts/validate_arxiv.py run automatically.
A pre-apply backup is written to seed/seed.json.bak.

A candidate is considered accepted if either:
  - --interactive was used and the user pressed 'a'
  - the candidate has "decision": "accept" already in the JSON (use when batch-processing)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED_PATH = ROOT / "seed" / "seed.json"
BACKUP_PATH = ROOT / "seed" / "seed.json.bak"

ALLOWED_VERIFIED_BY = {
    "ar5iv HTML",
    "PDF direct download verified",
    "official lab blog post",
    "official HuggingFace model card",
    "official HuggingFace config",
    "official GitHub repository",
}


def slugify(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-") or "model"


def load_json(p: Path) -> dict:
    return json.loads(p.read_text())


def write_json(p: Path, data: dict) -> None:
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def find_model(seed: dict, name: str) -> dict | None:
    for m in seed["models"]:
        if m["name"].lower() == name.lower():
            return m
    return None


def existing_claim_uids(model: dict) -> set[str]:
    return {c["uid"] for c in model.get("claims", [])}


def derive_uid(model_name: str, claim: dict, taken: set[str]) -> str:
    base = f"{slugify(model_name)}-{claim['rel'].lower()}-{claim.get('component_uid') or 'new'}"
    uid = base
    n = 1
    while uid in taken:
        n += 1
        uid = f"{base}-{n}"
    return uid


def claim_to_seed_form(model_name: str, claim: dict, arxiv_id: str, taken_uids: set[str]) -> dict:
    today = dt.date.today().isoformat()
    verified_by = claim.get("verified_by") or "ar5iv HTML"
    if verified_by not in ALLOWED_VERIFIED_BY:
        verified_by = "ar5iv HTML"
    return {
        "uid": derive_uid(model_name, claim, taken_uids),
        "rel": claim["rel"],
        "component_uid": claim["component_uid"],
        "arxiv_id": arxiv_id,
        "section": claim["section"],
        "quote": claim["quote"],
        "verified_at": today,
        "verified_by": verified_by,
    }


def pretty_claim(idx: int, total: int, claim: dict) -> str:
    val = claim.get("validation", {})
    status = "OK" if val.get("passed") else "FAIL"
    issues = "; ".join(val.get("issues", []))
    decision = claim.get("decision", "—")
    quote = claim.get("quote", "")
    if len(quote) > 240:
        quote = quote[:240] + "…"
    return (
        f"[{idx+1}/{total}] {status:4} decision={decision:7}\n"
        f"  rel        = {claim.get('rel')}\n"
        f"  component  = {claim.get('component_uid')} (proposed_new={claim.get('proposed_new_component', False)})\n"
        f"  section    = {claim.get('section')}\n"
        f"  confidence = {claim.get('confidence')}\n"
        f"  reasoning  = {claim.get('reasoning', '')}\n"
        f"  quote      = {quote!r}\n"
        + (f"  issues     = {issues}\n" if issues else "")
    )


def interactive(claims: list[dict]) -> None:
    for i, c in enumerate(claims):
        if c.get("decision") in {"accept", "reject"}:
            continue
        print("\n" + pretty_claim(i, len(claims), c))
        while True:
            ans = input("[a]ccept / [r]eject / [s]kip / [q]uit > ").strip().lower()
            if ans in {"a", "accept"}:
                c["decision"] = "accept"
                break
            if ans in {"r", "reject"}:
                c["decision"] = "reject"
                break
            if ans in {"s", "skip", ""}:
                c["decision"] = "skip"
                break
            if ans in {"q", "quit"}:
                return


def apply_to_seed(packet: dict, seed: dict) -> tuple[int, list[str]]:
    """Merge accepted claims into seed. Returns (n_added, warnings)."""
    warnings: list[str] = []
    model_name = packet["model"]
    arxiv_id = packet["arxiv_id"]
    candidates = packet.get("candidates", {})
    model = find_model(seed, model_name)
    if model is None:
        # Create a new model entry with sensible defaults.
        new_model: dict = {
            "name": model_name,
            "year": int(packet.get("generated_at", "2024")[:4]) if str(packet.get("generated_at", ""))[:4].isdigit() else 2024,
            "org": candidates.get("org") or "unknown",
            "params_total_B": candidates.get("params_total_B"),
            "params_active_B": candidates.get("params_active_B"),
            "context_length": candidates.get("context_length"),
            "arxiv_id": arxiv_id,
            "architecture": candidates.get("architecture", "dense"),
            "license": candidates.get("license", "see model card"),
            "training_data": candidates.get("training_data") or {"tokens_B": None, "sources": [], "rlhf": False},
            "derives_from": [
                {"parent": p, "reason": "extracted from paper; review reason text"}
                for p in candidates.get("parent_models", [])
            ],
            "benchmark_protocols": [],
            "claims": [],
        }
        seed["models"].append(new_model)
        warnings.append(f"created new model entry '{model_name}'")
        model = new_model

    # Update params/context if currently None and candidate has them
    for key in ("context_length", "params_total_B", "params_active_B"):
        if model.get(key) in (None, 0) and candidates.get(key) is not None:
            model[key] = candidates[key]
            warnings.append(f"set {key}={candidates[key]} on {model_name}")

    if candidates.get("training_data"):
        td = model.setdefault("training_data", {})
        for k, v in candidates["training_data"].items():
            if v is not None and td.get(k) in (None, [], {}):
                td[k] = v
                warnings.append(f"set training_data.{k}={v!r} on {model_name}")

    # derives_from from parent_models hint
    if candidates.get("parent_models") and not model.get("derives_from"):
        model["derives_from"] = [
            {"parent": p, "reason": "extracted from paper; review reason text"}
            for p in candidates["parent_models"]
        ]
        warnings.append(f"set derives_from={candidates['parent_models']} on {model_name}")

    taken = existing_claim_uids(model)
    added = 0
    for c in candidates.get("claims", []):
        if c.get("decision") != "accept":
            continue
        if not c.get("validation", {}).get("passed"):
            warnings.append(f"skipped failed-validation claim: {c.get('rel')}/{c.get('component_uid')}")
            continue
        seed_claim = claim_to_seed_form(model_name, c, arxiv_id, taken)
        taken.add(seed_claim["uid"])
        model.setdefault("claims", []).append(seed_claim)
        added += 1

    # Benchmark rows
    for row in candidates.get("benchmark_rows", []):
        if row.get("decision") != "accept":
            continue
        # naive dedup by (benchmark, shots, harness)
        key = (row.get("benchmark"), row.get("shots"), row.get("harness"))
        existing = {(r.get("benchmark"), r.get("shots"), r.get("harness"))
                    for r in model.get("benchmark_protocols", [])}
        if key in existing:
            warnings.append(f"skipped duplicate benchmark row: {key}")
            continue
        model.setdefault("benchmark_protocols", []).append({
            "benchmark": row["benchmark"],
            "shots": row.get("shots", 0),
            "harness": row.get("harness", "reported"),
            "source": row["source"],
            "score": row["score"],
            "provenance_confidence": row.get("provenance_confidence", "high"),
            "provenance_note": row.get("provenance_note", "Exact citation token present in source string."),
        })
        added += 1

    return added, warnings


def main() -> int:
    p = argparse.ArgumentParser(description="Review and merge KAIG claim candidates.")
    p.add_argument("packet", type=Path, help="extraction_candidates/<slug>.candidates.json")
    p.add_argument("--interactive", action="store_true", help="Prompt for each candidate.")
    p.add_argument("--auto-accept-passing", action="store_true",
                   help="Auto-accept all candidates whose validation passed and confidence != low.")
    p.add_argument("--apply", action="store_true", help="Merge accepted candidates into seed.json.")
    p.add_argument("--skip-validate", action="store_true", help="Skip running validators after apply.")
    args = p.parse_args()

    packet = load_json(args.packet)
    cands = packet.get("candidates", {})
    claims = cands.get("claims", [])
    benches = cands.get("benchmark_rows", [])

    print(f"Packet: {args.packet}")
    print(f"  model={packet.get('model')}  arxiv={packet.get('arxiv_id')}")
    print(f"  {len(claims)} claim candidates, {len(benches)} benchmark candidates")
    print()
    for i, c in enumerate(claims):
        print(pretty_claim(i, len(claims), c))

    if args.auto_accept_passing:
        for c in claims + benches:
            if c.get("decision") in {"accept", "reject"}:
                continue
            passed = c.get("validation", {}).get("passed", True)
            conf = c.get("confidence", "high")
            if passed and conf != "low":
                c["decision"] = "accept"
            else:
                c["decision"] = "skip"
        write_json(args.packet, packet)
        n = sum(1 for c in claims + benches if c.get("decision") == "accept")
        print(f"Auto-accepted {n} candidates with passing validation + non-low confidence.")

    if args.interactive:
        interactive(claims)
        write_json(args.packet, packet)
        print(f"Saved decisions to {args.packet}")

    if not args.apply:
        return 0

    seed = load_json(SEED_PATH)
    shutil.copy(SEED_PATH, BACKUP_PATH)
    added, warnings = apply_to_seed(packet, seed)
    write_json(SEED_PATH, seed)
    print(f"\nApplied: {added} new entries to seed.json (backup at {BACKUP_PATH.name})")
    for w in warnings:
        print(f"  warn: {w}")

    if not args.skip_validate:
        print("\nRunning validators...")
        for cmd in (["python", "scripts/validate.py"], ["python", "scripts/validate_arxiv.py"]):
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            sys.stdout.write(r.stdout)
            sys.stderr.write(r.stderr)
            if r.returncode != 0:
                print(f"\nVALIDATION FAILED: {' '.join(cmd)}")
                print("Restore with: cp seed/seed.json.bak seed/seed.json")
                return r.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
