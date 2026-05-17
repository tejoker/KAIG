"""
Validates arxiv IDs in seed.json for format correctness:
- YYMM prefix: year 17-99, month 01-12
- Sequence number in plausible range (< 35000)
- No duplicate IDs

Run with --network to also verify each ID resolves on arxiv.org (slow, manual only).
"""

import json
import re
import sys
import time
from pathlib import Path

SEED_PATH = Path(__file__).parent.parent / "seed" / "seed.json"

# IDs known to use non-standard format (blog posts, model cards)
KNOWN_NON_ARXIV = {
    "databricks-dbrx-2024",
    "hf-aya-23-8b",
    "hf-aya-expanse-32b",
    "hf-c4ai-command-r-v01",
    "hf-codeqwen1-5-7b",
    "hf-hermes-3-70b",
    "hf-llama-3-3-70b",
    "hf-mathstral-7b-v01",
    "hf-medalpaca-13b",
    "hf-mistral-large-instruct-2407",
    "hf-mistral-small-instruct-2409",
    "hf-mpt-30b",
    "hf-open-llama-7b-v2",
    "hf-phi-2",
    "hf-qwen1-5",
    "hf-seallm-7b-v2",
    "hf-snowflake-arctic-instruct",
    "hf-stanford-alpaca-7b",
    "hf-swallow-13b-hf",
    "hf-vicuna-13b-v1-5",
    "hf-yi-1-5-34b",
    "meta-llama-3-2-2024",
    "openai-gpt1-2018",
    "openai-gpt2-2019",
}

ARXIV_RE = re.compile(r"^(\d{2})(\d{2})\.(\d{4,5})$")

# Rough upper bound on submissions per month historically observed
# July 2024 peaked ~22000; we cap at 34999 to catch fabricated high IDs
MAX_SEQ = 34999

# ArXiv YYMM lower bound — Transformer paper is 1706
MIN_YY = 17


def validate_format(arxiv_id: str) -> str | None:
    """Return error string or None if valid."""
    if arxiv_id in KNOWN_NON_ARXIV:
        return None
    m = ARXIV_RE.match(arxiv_id)
    if not m:
        return f"bad format (expected YYMM.NNNNN): {arxiv_id}"
    yy, mm, seq = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if mm < 1 or mm > 12:
        return f"impossible month {mm:02d} in {arxiv_id}"
    if yy < MIN_YY:
        return f"year {yy:02d} predates arxiv new-style IDs (2017+): {arxiv_id}"
    if seq > MAX_SEQ:
        return f"sequence {seq} implausibly high (cap {MAX_SEQ}) in {arxiv_id}: likely fabricated"
    return None


def check_network(arxiv_id: str) -> str | None:
    """Return error string or None if ID resolves on arxiv.org."""
    import urllib.request
    import urllib.error

    url = f"https://arxiv.org/abs/{arxiv_id}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "kaig-validator/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status != 200:
                return f"HTTP {resp.status} for {arxiv_id}"
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code} for {arxiv_id}"
    except Exception as e:
        return f"network error for {arxiv_id}: {e}"
    return None


def main():
    network = "--network" in sys.argv

    with open(SEED_PATH) as f:
        data = json.load(f)

    errors = []
    seen = set()

    for p in data["papers"]:
        aid = p.get("arxiv_id", "")
        if not aid:
            errors.append(f"paper '{p.get('title', '?')}' missing arxiv_id")
            continue
        if aid in seen:
            errors.append(f"duplicate arxiv_id: {aid}")
        seen.add(aid)

        err = validate_format(aid)
        if err:
            errors.append(err)
        elif network:
            err = check_network(aid)
            if err:
                errors.append(err)
            time.sleep(0.5)  # be polite

    if errors:
        print(f"ARXIV VALIDATION FAILED — {len(errors)} error(s):\n")
        for e in errors:
            print(f"  {e}")
        sys.exit(1)
    else:
        mode = " (+ network)" if network else " (format only)"
        print(f"OK{mode} — {len(seen)} arxiv IDs validated.")


if __name__ == "__main__":
    main()
