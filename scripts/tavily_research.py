"""
Tavily-backed source discovery for KAIG curation.

This script finds candidate primary/official sources and writes a review packet.
It does not mutate seed/seed.json. A curator must still extract exact quotes/config
snippets and pass the normal validators before data enters the graph.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
DEFAULT_OUTPUT_DIR = ROOT / "research_packets"
TAVILY_ENDPOINT = "https://api.tavily.com/search"

SOURCE_HIERARCHY = [
    "primary_paper_or_technical_report",
    "official_huggingface_model_card",
    "official_huggingface_config",
    "official_github_repository",
    "discovery_only",
]


def load_env(path: Path = ENV_PATH) -> dict[str, str]:
    env = dict(os.environ)
    if not path.exists():
        return env

    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return env


def parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "model"


def default_queries(model: str, org: str | None) -> list[str]:
    org_part = f" {org}" if org else ""
    return [
        f"{model}{org_part} architecture paper arxiv technical report",
        f"{model}{org_part} model card HuggingFace config architecture",
        f"{model}{org_part} official GitHub repository config",
        f"{model}{org_part} benchmark MMLU HumanEval GSM8K table",
    ]


def model_terms(model: str) -> list[str]:
    base = model.strip().lower()
    terms = {base, base.replace("-", " "), base.replace("-", "")}
    return [term for term in terms if term]


def mentions_model(text: str, model: str) -> bool:
    lowered = text.lower()
    for term in model_terms(model):
        if " " in term or "-" in term:
            if term in lowered:
                return True
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", lowered):
            return True
    return False


ORG_OWNER_HINTS = {
    "01.ai": {"01-ai", "01ai"},
    "ai21 labs": {"ai21labs", "ai21"},
    "alibaba": {"qwen", "alibaba-nlp"},
    "allenai": {"allenai"},
    "cohere": {"coherelabs", "cohere"},
    "databricks": {"databricks"},
    "deepseek ai": {"deepseek-ai"},
    "google": {"google"},
    "google deepmind": {"google", "google-deepmind"},
    "meta": {"meta-llama", "facebook"},
    "microsoft": {"microsoft"},
    "mistral ai": {"mistralai"},
    "tii": {"tiiuae"},
}


def official_owner_hints(org: str | None) -> set[str]:
    if not org:
        return set()
    return ORG_OWNER_HINTS.get(org.strip().lower(), {slugify(org)})


def repository_owner(path: str) -> str:
    return path.strip("/").split("/", 1)[0].lower()


def owner_matches_org(path: str, org: str | None) -> bool:
    hints = official_owner_hints(org)
    if not hints:
        return False
    return repository_owner(path) in hints


def classify_source(
    url: str,
    *,
    model: str,
    org: str | None = None,
    title: str = "",
    content: str = "",
) -> dict[str, str | int]:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    text = f"{title} {content}".lower()
    is_target_relevant = mentions_model(f"{url} {title} {content}", model)
    is_target_named_source = mentions_model(f"{url} {title}", model)

    if host.endswith("arxiv.org") or host.endswith("ar5iv.labs.arxiv.org"):
        if not is_target_named_source:
            return {
                "source_class": "discovery_only",
                "rank": 5,
                "accepted_for": "source discovery only",
                "verification_rule": "Arxiv result mentions the model only in body/snippet or not at all; confirm it is the release paper before using.",
            }
        return {
            "source_class": "primary_paper_or_technical_report",
            "rank": 1,
            "accepted_for": "architecture, lineage, training claims, benchmark tables",
            "verification_rule": "Read the paper/report and extract exact section plus verbatim quote.",
        }

    if host.endswith("huggingface.co"):
        if path.startswith(("/docs/", "/spaces/", "/datasets/", "/papers/")):
            return {
                "source_class": "discovery_only",
                "rank": 5,
                "accepted_for": "source discovery only",
                "verification_rule": "HuggingFace docs/spaces/datasets/papers are not official model cards.",
            }
        if org and not owner_matches_org(path, org):
            return {
                "source_class": "discovery_only",
                "rank": 5,
                "accepted_for": "source discovery only",
                "verification_rule": (
                    "HuggingFace owner does not match the expected releasing organization; "
                    "treat as a lead unless official ownership is proven."
                ),
            }
        if "/blob/" in path and "config.json" in path:
            return {
                "source_class": "official_huggingface_config",
                "rank": 3,
                "accepted_for": "implementation/config values only",
                "verification_rule": "Confirm the repository belongs to the releasing organization.",
            }
        if "/commit/" in path:
            return {
                "source_class": "official_huggingface_config",
                "rank": 3,
                "accepted_for": "implementation/config values only",
                "verification_rule": "Confirm the commit belongs to the official model repository.",
            }
        if is_target_relevant:
            return {
                "source_class": "official_huggingface_model_card",
                "rank": 2,
                "accepted_for": "release metadata; fallback architecture evidence when no paper exists",
                "verification_rule": "Confirm the model card is official and maintained by the releasing organization.",
            }
        return {
            "source_class": "discovery_only",
            "rank": 5,
            "accepted_for": "source discovery only",
            "verification_rule": "HuggingFace result does not clearly mention the target model.",
        }

    if host.endswith("github.com"):
        if org and not owner_matches_org(path, org):
            return {
                "source_class": "discovery_only",
                "rank": 5,
                "accepted_for": "source discovery only",
                "verification_rule": (
                    "GitHub owner does not match the expected releasing organization; "
                    "do not use as official evidence without manual confirmation."
                ),
            }
        return {
            "source_class": "official_github_repository",
            "rank": 4,
            "accepted_for": "implementation/config evidence and release metadata",
            "verification_rule": "Confirm the repository is official, not a fork or third-party wrapper.",
        }

    if "paper" in text or "technical report" in text:
        note = "Potential paper/report lead; follow it to a primary source before extracting claims."
    else:
        note = "Discovery only; do not use directly as claim evidence."

    return {
        "source_class": "discovery_only",
        "rank": 5,
        "accepted_for": "source discovery only",
        "verification_rule": note,
    }


def tavily_search(
    *,
    api_key: str,
    query: str,
    search_depth: str,
    max_results: int,
    include_raw_content: bool,
    include_domains: list[str],
) -> dict:
    payload = {
        "api_key": api_key,
        "query": query,
        "search_depth": search_depth,
        "max_results": max_results,
        "include_answer": False,
        "include_raw_content": include_raw_content,
    }
    if include_domains:
        payload["include_domains"] = include_domains

    request = urllib.request.Request(
        TAVILY_ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Tavily HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Tavily request failed: {exc}") from exc


def build_packet(args, env: dict[str, str]) -> dict:
    api_key = env.get("TAVILY_API_KEY", "").strip()
    if not api_key and not args.dry_run:
        raise RuntimeError("TAVILY_API_KEY is missing. Add it to .env or the environment.")

    search_depth = args.search_depth or env.get("TAVILY_SEARCH_DEPTH", "advanced")
    max_results = args.max_results or int(env.get("TAVILY_MAX_RESULTS", "5"))
    include_raw_content = parse_bool(env.get("TAVILY_INCLUDE_RAW_CONTENT"), default=False)
    include_domains = args.include_domain or parse_csv(env.get("TAVILY_INCLUDE_DOMAINS"))

    queries = default_queries(args.model, args.org)
    queries.extend(args.query)

    packet = {
        "model": args.model,
        "org": args.org,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "dry_run" if args.dry_run else "tavily_search",
        "source_hierarchy": SOURCE_HIERARCHY,
        "search_config": {
            "search_depth": search_depth,
            "max_results": max_results,
            "include_raw_content": include_raw_content,
            "include_domains": include_domains,
        },
        "queries": queries,
        "sources": [],
        "curation_guardrails": [
            "Tavily results are discovery leads, not evidence.",
            "Use DERIVES_FROM only when a primary/official source explicitly states lineage.",
            "Use paper/report evidence for architecture, training, and benchmark claims when available.",
            "Use official HuggingFace/GitHub only for official fallback or config evidence.",
            "Extract exact section plus verbatim quote or exact config snippet before editing seed.json.",
        ],
    }

    seen_urls = set()
    for query in queries:
        if args.dry_run:
            continue

        result = tavily_search(
            api_key=api_key,
            query=query,
            search_depth=search_depth,
            max_results=max_results,
            include_raw_content=include_raw_content,
            include_domains=include_domains,
        )
        for item in result.get("results", []):
            url = item.get("url", "")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            title = item.get("title", "")
            content = item.get("content", "")
            classification = classify_source(
                url,
                model=args.model,
                org=args.org,
                title=title,
                content=content,
            )
            packet["sources"].append(
                {
                    "url": url,
                    "title": title,
                    "snippet": content,
                    "tavily_score": item.get("score"),
                    "found_by_query": query,
                    **classification,
                }
            )

    packet["sources"].sort(key=lambda source: (source["rank"], -(source.get("tavily_score") or 0)))
    packet["next_steps"] = [
        "Review rank 1-4 sources and reject unofficial HuggingFace/GitHub results.",
        "Fetch/read approved sources directly.",
        "Extract claims into KAIG JSON only with exact source evidence.",
        "Run python scripts/validate.py, python scripts/validate_arxiv.py, and tests.",
    ]
    return packet


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover KAIG curation sources with Tavily.")
    parser.add_argument("--model", required=True, help="Model or model family to research.")
    parser.add_argument("--org", help="Releasing organization, when known.")
    parser.add_argument("--query", action="append", default=[], help="Additional Tavily query.")
    parser.add_argument("--include-domain", action="append", default=[], help="Allowed domain.")
    parser.add_argument("--search-depth", choices=["basic", "advanced"], help="Tavily search depth.")
    parser.add_argument("--max-results", type=int, help="Max Tavily results per query.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--dry-run", action="store_true", help="Print queries without calling Tavily.")
    args = parser.parse_args()

    try:
        packet = build_packet(args, load_env())
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_name = (
        f"{slugify(args.model)}.dry-run.json"
        if args.dry_run
        else f"{slugify(args.model)}.sources.json"
    )
    output_path = args.output_dir / output_name
    output_path.write_text(json.dumps(packet, indent=2, ensure_ascii=False) + "\n")
    try:
        display_path = output_path.relative_to(ROOT)
    except ValueError:
        display_path = output_path
    print(f"Wrote {display_path}")
    if args.dry_run:
        print("Dry run only; no Tavily request was sent.")
    else:
        print(f"Discovered {len(packet['sources'])} candidate source(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
