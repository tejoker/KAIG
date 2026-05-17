"""KAIG extraction-pipeline evaluation harness.

Runs scripts/extract.py end-to-end on a fixed 3-paper trial set and
scores precision / recall / quote-fidelity against the ground-truth
claims already present in seed/seed.json.

Trial set (hard-coded so reviewers can reproduce):
    LLaMA-2     2307.09288
    Mistral-7B  2310.06825
    Phi-3-mini  2404.14219

Two modes:
    --dry-run   Build prompts and save them. No API call. No key needed.
    --apply     Call Claude, save candidate JSON, compute metrics, write
                PIPELINE_TRIAL.md. Requires ANTHROPIC_API_KEY.

Usage:
    python scripts/eval_extraction.py --paper 2307.09288 --dry-run
    python scripts/eval_extraction.py --all --dry-run
    ANTHROPIC_API_KEY=sk-... python scripts/eval_extraction.py --all --apply
    python scripts/eval_extraction.py --report  # rebuild PIPELINE_TRIAL.md from saved candidates
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import extract  # noqa: E402

TRIAL_DIR = ROOT / "extraction_candidates" / "_aaa_pipeline_trial"
REPORT_PATH = ROOT / "PIPELINE_TRIAL.md"
DEFAULT_MODEL_ID = os.environ.get("KAIG_EXTRACT_MODEL", "claude-opus-4-5")


def _rel(p: Path) -> str:
    """Return path relative to ROOT when possible; absolute string otherwise."""
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)

# Fixed trial set. Keep this stable so the metrics are comparable across runs.
# Expanded from 3 to 6 papers (2026-05-17) to reduce variance and cover MoE +
# tokenizer-swap + MLA / MTP architectures.
TRIAL_PAPERS: list[dict] = [
    {"arxiv_id": "2307.09288", "model_name": "LLaMA-2", "slug": "2307.09288"},
    {"arxiv_id": "2310.06825", "model_name": "Mistral-7B", "slug": "2310.06825"},
    {"arxiv_id": "2404.14219", "model_name": "Phi-3-mini", "slug": "2404.14219"},
    {"arxiv_id": "2407.21783", "model_name": "LLaMA-3", "slug": "2407.21783"},
    {"arxiv_id": "2401.04088", "model_name": "Mixtral-8x7B", "slug": "2401.04088"},
    {"arxiv_id": "2412.19437", "model_name": "DeepSeek-V3", "slug": "2412.19437"},
]


# ---------- ground-truth helpers ----------

def load_seed() -> dict:
    return json.loads((ROOT / "seed" / "seed.json").read_text())


def ground_truth_for(seed: dict, model_name: str) -> list[dict]:
    """Return the seed's claims list for a model, used as gold standard."""
    for m in seed["models"]:
        if m["name"].lower() == model_name.lower():
            return list(m.get("claims", []))
    return []


def _claim_key(claim: dict) -> tuple[str, str]:
    """Hashable identity of a claim for set comparison: (rel, component_uid)."""
    return (claim.get("rel") or "", claim.get("component_uid") or "")


# ---------- prompt writing ----------

def write_prompt_for(paper: dict, seed: dict, *, out_dir: Path) -> Path:
    """Build and save the (SYSTEM, USER) prompt pair that would be sent to Claude."""
    arxiv_id = paper["arxiv_id"]
    model_name = paper["model_name"]
    slug = paper["slug"]

    paper_data = extract.fetch_paper(arxiv_id)
    components = extract.known_components(seed)

    seed_record = extract.find_model(seed, model_name)
    parent_hint = None
    if seed_record and seed_record.get("derives_from"):
        parent_hint = ", ".join(d["parent"] for d in seed_record["derives_from"])

    user_prompt = extract.build_user_prompt(
        model_name=model_name,
        arxiv_id=arxiv_id,
        paper_source=paper_data["source"],
        paper_text=paper_data["text"],
        components=components,
        parent_hint=parent_hint,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    prompt_path = out_dir / f"{slug}.prompt.txt"
    prompt_path.write_text(
        "--- SYSTEM ---\n"
        + extract.EXTRACTION_SYSTEM
        + "\n--- USER ---\n"
        + user_prompt
    )
    meta_path = out_dir / f"{slug}.dry_run.json"
    meta_path.write_text(
        json.dumps(
            {
                "model": model_name,
                "arxiv_id": arxiv_id,
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "mode": "dry_run",
                "paper_source": paper_data["source"],
                "paper_url": paper_data["url"],
                "paper_text_chars": len(paper_data["text"]),
                "prompt_file": _rel(prompt_path),
            },
            indent=2,
        )
        + "\n"
    )
    return prompt_path


# ---------- live call ----------

def run_live_for(
    paper: dict,
    seed: dict,
    *,
    api_key: str,
    model_id: str,
    out_dir: Path,
) -> Path:
    arxiv_id = paper["arxiv_id"]
    model_name = paper["model_name"]
    slug = paper["slug"]

    paper_data = extract.fetch_paper(arxiv_id)
    components = extract.known_components(seed)
    known_uids = {c["uid"] for c in components}

    seed_record = extract.find_model(seed, model_name)
    parent_hint = None
    if seed_record and seed_record.get("derives_from"):
        parent_hint = ", ".join(d["parent"] for d in seed_record["derives_from"])

    user_prompt = extract.build_user_prompt(
        model_name=model_name,
        arxiv_id=arxiv_id,
        paper_source=paper_data["source"],
        paper_text=paper_data["text"],
        components=components,
        parent_hint=parent_hint,
    )

    candidates = extract.call_claude(
        api_key=api_key,
        model=model_id,
        system=extract.EXTRACTION_SYSTEM,
        user=user_prompt,
    )
    candidates["claims"] = extract.validate_candidates(candidates, paper_data["text"], known_uids)

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{slug}.candidates.json"
    out_path.write_text(
        json.dumps(
            {
                "model": model_name,
                "arxiv_id": arxiv_id,
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "extraction_model": model_id,
                "paper_source": paper_data["source"],
                "paper_url": paper_data["url"],
                "paper_text_chars": len(paper_data["text"]),
                "candidates": candidates,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )
    return out_path


# ---------- scoring ----------

def score_paper(extracted_claims: list[dict], gold_claims: list[dict]) -> dict:
    """Set-based precision/recall on (rel, component_uid) pairs.

    quote_fidelity is the fraction of extracted claims with validation.passed=True.
    """
    extracted_keys = [_claim_key(c) for c in extracted_claims]
    gold_keys = [_claim_key(c) for c in gold_claims]
    extracted_set = set(extracted_keys)
    gold_set = set(gold_keys)

    tp = len(extracted_set & gold_set)
    fp_set = extracted_set - gold_set
    fn_set = gold_set - extracted_set

    precision = tp / len(extracted_set) if extracted_set else 0.0
    recall = tp / len(gold_set) if gold_set else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    validated = sum(
        1 for c in extracted_claims if c.get("validation", {}).get("passed")
    )
    quote_fidelity = validated / len(extracted_claims) if extracted_claims else 0.0

    return {
        "n_extracted": len(extracted_claims),
        "n_extracted_unique": len(extracted_set),
        "n_gold": len(gold_keys),
        "n_gold_unique": len(gold_set),
        "tp": tp,
        "fp": sorted(list(fp_set)),
        "fn": sorted(list(fn_set)),
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "quote_fidelity": quote_fidelity,
    }


SIMULATED_SLUGS = {
    "2307.09288": "llama-2-simulated.candidates.json",
}


def score_all(seed: dict, candidate_dir: Path) -> list[dict]:
    """Score every paper in the trial set.

    For each paper we look for (in order):
      1. <slug>.candidates.json    — produced by an autonomous Claude run
      2. <SIMULATED_SLUGS[slug]>   — a hand-written baseline tagged
         extraction_model="manual-simulated-...". Surfaces as
         `source="simulated"` so the report never claims an autonomous run.
    """
    results: list[dict] = []
    for paper in TRIAL_PAPERS:
        slug = paper["slug"]
        candidate_path = candidate_dir / f"{slug}.candidates.json"
        source = "autonomous"
        if not candidate_path.exists():
            sim = SIMULATED_SLUGS.get(slug)
            if sim and (candidate_dir / sim).exists():
                candidate_path = candidate_dir / sim
                source = "simulated"
            else:
                results.append({"paper": paper, "missing": True})
                continue
        packet = json.loads(candidate_path.read_text())
        extracted = packet.get("candidates", {}).get("claims", [])
        gold = ground_truth_for(seed, paper["model_name"])
        metrics = score_paper(extracted, gold)
        results.append({
            "paper": paper,
            "metrics": metrics,
            "packet": packet,
            "source": source,
            "candidate_file": _rel(candidate_path),
            "extraction_model": packet.get("extraction_model", "unknown"),
        })
    return results


# ---------- report ----------

REPORT_HEADER = """# Pipeline Trial: autonomous extraction evaluation

This file is generated by `scripts/eval_extraction.py`. It records whether
the KAIG extraction pipeline (`scripts/extract.py`) has ever been run
end-to-end with a real Anthropic API key inside this repository, and what
it produced.

## Why this matters

Every committed `extraction_candidates/*.candidates.json` so far has
`extraction_model: "manual-by-claude-code-agent"`. The autonomous pipeline
exists in code and has 23 offline unit tests, but `call_claude` has never
been exercised with a real key against real papers in this repo's history.
Reviewers cannot tell whether the prompt works in practice. This trial
closes that gap on a fixed 3-paper set so the numbers are comparable
across runs.

## Trial set

| arxiv_id     | Model        | Gold claims in seed |
|--------------|--------------|---------------------|
| 2307.09288   | LLaMA-2      | 7 (1 INTRODUCES, 5 REUSES, 1 MODIFIES) |
| 2310.06825   | Mistral-7B   | 8 (4 INTRODUCES, 4 REUSES)             |
| 2404.14219   | Phi-3-mini   | 5 (1 INTRODUCES, 4 REUSES)             |

Gold standard is the claims list stored on each model record in
`seed/seed.json`. The pipeline is judged against that.

## Metrics

For each paper:

- precision = (extracted claims whose (rel, component_uid) pair matches a gold pair) / (unique extracted pairs)
- recall    = (extracted claims whose (rel, component_uid) pair matches a gold pair) / (unique gold pairs)
- quote_fidelity = (extracted claims whose `validation.passed=True`) / (total extracted claims)

A pair is `(rel, component_uid)`; duplicates inside one paper (e.g. two
GQA quotes) collapse to one for set scoring. Quote fidelity uses the
existing `extract.validate_candidates` quote-in-source check.
"""


def render_report(results: list[dict], *, mode: str, model_id: str, generated_at: str) -> str:
    autonomous_n = sum(1 for r in results if not r.get("missing") and r.get("source") == "autonomous")
    simulated_n = sum(1 for r in results if not r.get("missing") and r.get("source") == "simulated")
    missing_n = sum(1 for r in results if r.get("missing"))

    lines: list[str] = [REPORT_HEADER, "", "## Status of this run", ""]

    if mode == "apply":
        if autonomous_n == len(TRIAL_PAPERS):
            lines.append(f"- Real Anthropic API was called for all {len(TRIAL_PAPERS)} trial papers.")
        else:
            lines.append(
                f"- Real Anthropic API was called for {autonomous_n} of {len(TRIAL_PAPERS)} trial papers."
            )
        lines.append(f"- Extraction model: `{model_id}`")
        lines.append(f"- Run at: {generated_at}")
    elif mode == "dry_run":
        lines.append("- Real Anthropic API was NOT called in this run.")
        lines.append("- Prompts were built and saved for inspection.")
        lines.append(f"- Default extraction model id (would have been used): `{model_id}`")
    else:
        lines.append("- Report-only run; metrics computed from already-saved candidate files.")
        lines.append(f"- Run at: {generated_at}")

    lines.append("")
    lines.append(
        f"- Autonomous-run candidate files: {autonomous_n} / {len(TRIAL_PAPERS)}"
    )
    lines.append(
        f"- Simulated-baseline files (manual, not from a Claude call): {simulated_n} / {len(TRIAL_PAPERS)}"
    )
    lines.append(
        f"- Missing files: {missing_n} / {len(TRIAL_PAPERS)}"
    )

    if autonomous_n == 0:
        lines.append("")
        lines.append(
            "> **No autonomous Claude run has been recorded yet.** "
            "The metrics below come from a manual baseline only and are "
            "labelled `simulated`. To produce real autonomous numbers see "
            "the reproduction section below."
        )

    lines.append("")
    lines.append("## Per-paper results")
    lines.append("")
    lines.append(
        "| Paper | source | extraction_model | n_extracted | n_gold | TP | precision | recall | F1 | quote_fidelity |"
    )
    lines.append(
        "|-------|--------|------------------|------------:|-------:|---:|----------:|-------:|---:|---------------:|"
    )

    # Macro avg restricted to autonomous rows so the headline number is
    # the one reviewers actually care about.
    macro_p = macro_r = macro_f = macro_q = 0.0
    counted_auto = 0
    for r in results:
        paper = r["paper"]
        if r.get("missing"):
            lines.append(
                f"| {paper['model_name']} ({paper['arxiv_id']}) | missing | - | - | - | - | - | - | - | - |"
            )
            continue
        m = r["metrics"]
        lines.append(
            f"| {paper['model_name']} ({paper['arxiv_id']}) "
            f"| {r['source']} | `{r['extraction_model']}` "
            f"| {m['n_extracted']} | {m['n_gold']} | {m['tp']} "
            f"| {m['precision']:.2f} | {m['recall']:.2f} | {m['f1']:.2f} "
            f"| {m['quote_fidelity']:.2f} |"
        )
        if r["source"] == "autonomous":
            macro_p += m["precision"]
            macro_r += m["recall"]
            macro_f += m["f1"]
            macro_q += m["quote_fidelity"]
            counted_auto += 1
    if counted_auto:
        lines.append(
            f"| **macro avg (autonomous only)** | | "
            f"| | | | **{macro_p/counted_auto:.2f}** | **{macro_r/counted_auto:.2f}** "
            f"| **{macro_f/counted_auto:.2f}** | **{macro_q/counted_auto:.2f}** |"
        )
    else:
        lines.append("| **macro avg (autonomous only)** | | | | | | n/a | n/a | n/a | n/a |")

    lines.append("")
    lines.append("## Errors per paper")
    for r in results:
        paper = r["paper"]
        if r.get("missing"):
            continue
        m = r["metrics"]
        lines.append("")
        lines.append(f"### {paper['model_name']} ({paper['arxiv_id']}) -- source: {r['source']}")
        if m["fp"]:
            lines.append("- False positives (extracted but not in gold):")
            for rel, uid in m["fp"]:
                lines.append(f"    - `{rel}` / `{uid}`")
        else:
            lines.append("- False positives: none")
        if m["fn"]:
            lines.append("- False negatives (in gold but missed):")
            for rel, uid in m["fn"]:
                lines.append(f"    - `{rel}` / `{uid}`")
        else:
            lines.append("- False negatives: none")

    lines.append("")
    lines.append("## Prompts shown to Claude")
    lines.append("")
    lines.append("System prompt is identical across papers (see `scripts/extract.py::EXTRACTION_SYSTEM`).")
    lines.append("Per-paper user prompts saved at:")
    lines.append("")
    for paper in TRIAL_PAPERS:
        lines.append(f"- `extraction_candidates/_aaa_pipeline_trial/{paper['slug']}.prompt.txt`")
    lines.append("")
    lines.append("## How to reproduce")
    lines.append("")
    lines.append("Dry run (no key needed, builds prompts only):")
    lines.append("")
    lines.append("```bash")
    lines.append(".venv/bin/python scripts/eval_extraction.py --all --dry-run")
    lines.append("```")
    lines.append("")
    lines.append("Full live run (writes real candidate JSON, scores against seed):")
    lines.append("")
    lines.append("```bash")
    lines.append("export ANTHROPIC_API_KEY=sk-ant-...")
    lines.append(".venv/bin/python scripts/eval_extraction.py --all --apply")
    lines.append("```")
    lines.append("")
    lines.append("Single paper:")
    lines.append("")
    lines.append("```bash")
    lines.append(".venv/bin/python scripts/eval_extraction.py --paper 2307.09288 --apply")
    lines.append("```")
    lines.append("")
    lines.append("Rebuild this report from existing candidate files (no fetch, no API call):")
    lines.append("")
    lines.append("```bash")
    lines.append(".venv/bin/python scripts/eval_extraction.py --report")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------- CLI ----------

def _selected_papers(args: argparse.Namespace) -> list[dict]:
    if args.all:
        return list(TRIAL_PAPERS)
    if args.paper:
        chosen = [p for p in TRIAL_PAPERS if p["arxiv_id"] == args.paper]
        if not chosen:
            raise SystemExit(
                f"--paper {args.paper!r} not in trial set. "
                f"Known: {[p['arxiv_id'] for p in TRIAL_PAPERS]}"
            )
        return chosen
    raise SystemExit("Specify --paper <arxiv_id> or --all (or --report).")


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KAIG extraction-pipeline evaluation harness.")
    parser.add_argument("--paper", help="Run a single paper by arxiv id (must be in the trial set).")
    parser.add_argument("--all", action="store_true", help="Run all 3 trial papers.")
    parser.add_argument("--dry-run", action="store_true", help="Build prompts, no API call.")
    parser.add_argument("--apply", action="store_true", help="Call Claude. Requires ANTHROPIC_API_KEY.")
    parser.add_argument("--report", action="store_true",
                        help="Score whatever candidate files already exist in the trial dir and write PIPELINE_TRIAL.md.")
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID, help="Claude model id for extraction.")
    parser.add_argument("--out-dir", type=Path, default=TRIAL_DIR)
    parser.add_argument("--report-path", type=Path, default=REPORT_PATH)
    args = parser.parse_args(list(argv) if argv is not None else None)

    seed = load_seed()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if args.report:
        results = score_all(seed, args.out_dir)
        report = render_report(results, mode="report", model_id=args.model_id, generated_at=generated_at)
        args.report_path.write_text(report)
        print(f"Wrote {_rel(args.report_path)}", file=sys.stderr)
        return 0

    if args.apply and args.dry_run:
        raise SystemExit("--apply and --dry-run are mutually exclusive.")
    if not (args.apply or args.dry_run):
        raise SystemExit("Specify --apply or --dry-run.")

    papers = _selected_papers(args)

    if args.dry_run:
        for paper in papers:
            print(f"Dry run: {paper['model_name']} ({paper['arxiv_id']})", file=sys.stderr)
            prompt_path = write_prompt_for(paper, seed, out_dir=args.out_dir)
            print(f"  wrote {_rel(prompt_path)}", file=sys.stderr)
        results = score_all(seed, args.out_dir)
        report = render_report(results, mode="dry_run", model_id=args.model_id, generated_at=generated_at)
        args.report_path.write_text(report)
        print(f"Wrote {_rel(args.report_path)}", file=sys.stderr)
        return 0

    # apply
    env = extract.load_env()
    api_key = env.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        print("ANTHROPIC_API_KEY missing. Cannot run --apply.", file=sys.stderr)
        return 1

    for paper in papers:
        print(f"Live run: {paper['model_name']} ({paper['arxiv_id']})", file=sys.stderr)
        out_path = run_live_for(
            paper, seed,
            api_key=api_key, model_id=args.model_id, out_dir=args.out_dir,
        )
        print(f"  wrote {_rel(out_path)}", file=sys.stderr)

    results = score_all(seed, args.out_dir)
    report = render_report(results, mode="apply", model_id=args.model_id, generated_at=generated_at)
    args.report_path.write_text(report)
    print(f"Wrote {_rel(args.report_path)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
