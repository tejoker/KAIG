"""
Validate Tavily source discovery packets.

This checks packet structure only. It does not verify that any source is true
evidence; curation still requires reading primary or official sources directly.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

try:
    from scripts import tavily_research
except ImportError:  # pragma: no cover - supports `python scripts/validate_packets.py`
    import tavily_research  # type: ignore

ROOT = Path(__file__).resolve().parent.parent
PACKET_DIR = ROOT / "research_packets"

ALLOWED_SOURCE_CLASSES = {
    "primary_paper_or_technical_report",
    "official_huggingface_model_card",
    "official_huggingface_config",
    "official_github_repository",
    "discovery_only",
}


def validate_packet(path: Path) -> list[str]:
    errors = []
    if path.name.endswith(".dry-run.json"):
        return errors

    try:
        packet = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        return [f"{path}: invalid JSON: {exc}"]

    for key in ("model", "generated_at", "mode", "source_hierarchy", "queries", "sources"):
        if key not in packet:
            errors.append(f"{path}: missing {key}")

    if packet.get("mode") == "dry_run":
        errors.append(f"{path}: dry_run packet must not use .sources.json")

    sources = packet.get("sources", [])
    if not isinstance(sources, list):
        errors.append(f"{path}: sources must be a list")
        return errors
    if not sources:
        errors.append(f"{path}: sources is empty")

    seen_urls = set()
    for index, source in enumerate(sources):
        prefix = f"{path}: sources[{index}]"
        url = source.get("url")
        if not url:
            errors.append(f"{prefix}: missing url")
        elif url in seen_urls:
            errors.append(f"{prefix}: duplicate url {url}")
        else:
            seen_urls.add(url)

        source_class = source.get("source_class")
        if source_class not in ALLOWED_SOURCE_CLASSES:
            errors.append(f"{prefix}: invalid source_class {source_class!r}")
        rank = source.get("rank")
        if not isinstance(rank, int) or not 1 <= rank <= 5:
            errors.append(f"{prefix}: rank must be integer 1..5")
        if not source.get("verification_rule"):
            errors.append(f"{prefix}: missing verification_rule")

        org = packet.get("org")
        if org and url and source_class in {
            "official_huggingface_model_card",
            "official_huggingface_config",
            "official_github_repository",
        }:
            parsed = urlparse(url)
            if parsed.netloc.endswith(("huggingface.co", "github.com")):
                if not tavily_research.owner_matches_org(parsed.path, org):
                    errors.append(
                        f"{prefix}: official source owner does not match org {org!r}: {url}"
                    )

    return errors


def validate(packet_dir: Path = PACKET_DIR) -> None:
    packet_paths = sorted(packet_dir.glob("*.json"))
    errors = []
    for path in packet_paths:
        if path.name.endswith(".sources.json") or path.name.endswith(".dry-run.json"):
            errors.extend(validate_packet(path))

    if errors:
        raise SystemExit("\n".join(errors))
    print(f"OK — {len(packet_paths)} source packet JSON files validated.")


if __name__ == "__main__":
    validate()
