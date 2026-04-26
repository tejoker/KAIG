"""
Validate claim contributions in contrib/claims/*.json.

This is the community "Claim PR" path: contributors add one verified claim file
without needing to edit seed.json directly.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parent.parent
SEED_PATH = ROOT / "seed" / "seed.json"
CLAIMS_DIR = ROOT / "contrib" / "claims"
SCHEMA_PATH = ROOT / "schema" / "claim_contribution.schema.json"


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


def _format_error_path(error) -> str:
    path = "$"
    for part in error.absolute_path:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}"
    return path


def _schema_errors(payload: dict) -> list[str]:
    schema = json.loads(SCHEMA_PATH.read_text())
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors: list[str] = []
    for error in sorted(validator.iter_errors(payload), key=lambda err: list(err.absolute_path)):
        errors.append(f"[schema]{_format_error_path(error)} {error.message}")
    return errors


def validate_claim_file(path: Path, *, seed: dict) -> list[str]:
    errors: list[str] = []
    try:
        payload = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        return [f"{path}: invalid JSON: {exc}"]

    errors.extend(_schema_errors(payload))

    model = payload.get("model")
    claim = payload.get("claim", {})
    if not isinstance(model, str) or not model.strip():
        return errors
    if not isinstance(claim, dict):
        return errors

    model_names = {m["name"] for m in seed.get("models", [])}
    component_uids = {c["uid"] for c in seed.get("components", [])}
    paper_ids = {p["arxiv_id"] for p in seed.get("papers", [])}
    existing_claim_uids = {cl["uid"] for m in seed.get("models", []) for cl in m.get("claims", [])}

    if model not in model_names:
        errors.append(f"[refs] unknown model: {model}")

    component_uid = claim.get("component_uid")
    if isinstance(component_uid, str) and component_uid not in component_uids:
        errors.append(f"[refs] unknown component_uid: {component_uid}")

    arxiv_id = claim.get("arxiv_id")
    if isinstance(arxiv_id, str) and arxiv_id != "TBD" and arxiv_id not in paper_ids:
        errors.append(f"[refs] arxiv_id not in seed papers: {arxiv_id}")

    uid = claim.get("uid")
    if isinstance(uid, str) and uid in existing_claim_uids:
        errors.append(f"[refs] claim uid already exists in seed: {uid}")

    verified_by = claim.get("verified_by")
    if isinstance(verified_by, str) and verified_by and verified_by not in ALLOWED_VERIFIED_BY:
        errors.append(f"[refs] verified_by not allowed: {verified_by!r}")

    verified_at = claim.get("verified_at")
    if isinstance(verified_at, str) and verified_at:
        try:
            parsed = date.fromisoformat(verified_at)
            if parsed > date.today():
                errors.append(f"[refs] verified_at is in the future: {verified_at}")
        except ValueError:
            # schema will also report this; keep a semantic hint anyway
            errors.append(f"[refs] verified_at must be ISO date YYYY-MM-DD: {verified_at}")

    return errors


def main() -> int:
    seed = json.loads(SEED_PATH.read_text())
    if not CLAIMS_DIR.exists():
        print("OK — no contrib/claims directory yet.")
        return 0

    claim_files = sorted(CLAIMS_DIR.glob("*.json"))
    if not claim_files:
        print("OK — no claim contribution files found.")
        return 0

    all_errors: list[str] = []
    for path in claim_files:
        errors = validate_claim_file(path, seed=seed)
        for e in errors:
            all_errors.append(f"{path}: {e}")

    if all_errors:
        print(f"CLAIM VALIDATION FAILED — {len(all_errors)} error(s):\n")
        for e in all_errors:
            print(f"  {e}")
        return 1

    print(f"OK — {len(claim_files)} claim contribution file(s) validated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

