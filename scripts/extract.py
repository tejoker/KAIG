"""
KAIG claim extraction pipeline.

Fetch an arxiv paper (HTML via ar5iv), call Claude to propose component
claims with verbatim quotes and section labels, validate every quote
appears in the fetched source, and write a candidate packet to
extraction_candidates/. The packet is NOT merged into seed.json; use
scripts/review.py to accept/reject/edit candidates.

Usage:
    python scripts/extract.py --arxiv-id 2407.21783 --model LLaMA-3.1-8B
    python scripts/extract.py --model LLaMA-3.1-8B   # arxiv_id read from seed.json
    python scripts/extract.py --arxiv-id 2407.21783 --dry-run   # write task packet only

Environment:
    ANTHROPIC_API_KEY   required unless --dry-run
    KAIG_EXTRACT_MODEL  override extraction model (default claude-opus-4-5)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
SEED_PATH = ROOT / "seed" / "seed.json"
OUTPUT_DIR = ROOT / "extraction_candidates"

AR5IV_URL = "https://ar5iv.labs.arxiv.org/html/{arxiv_id}"
ARXIV_ABS_URL = "https://arxiv.org/abs/{arxiv_id}"

DEFAULT_MODEL = os.environ.get("KAIG_EXTRACT_MODEL", "claude-opus-4-5")
MAX_OUTPUT_TOKENS = 8000
PAPER_MAX_CHARS = 180_000  # cap paper text to keep prompt size sane

ALLOWED_REL = {"INTRODUCES", "REUSES", "MODIFIES", "REMOVES"}
ALLOWED_VERIFIED_BY = {"ar5iv HTML", "PDF direct download verified"}


# ---------- env + seed helpers ----------

def load_env(path: Path = ENV_PATH) -> dict[str, str]:
    env = dict(os.environ)
    if not path.exists():
        return env
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return env


def load_seed() -> dict:
    return json.loads(SEED_PATH.read_text())


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "model"


def find_model(seed: dict, name: str) -> dict | None:
    for m in seed["models"]:
        if m["name"].lower() == name.lower():
            return m
    return None


def known_components(seed: dict) -> list[dict]:
    return [
        {"uid": c["uid"], "name": c["name"], "type": c["type"]}
        for c in seed["components"]
    ]


# ---------- paper fetch ----------

class _TextExtractor(HTMLParser):
    SKIP_TAGS = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__()
        self._buf: list[str] = []
        self._skip_depth = 0
        self._current_section: str | None = None
        self.sections: list[tuple[str, int]] = []  # (heading, char_offset)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._buf.append("\n\n")
        if tag in {"p", "br", "li", "section", "div", "tr"}:
            self._buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        self._buf.append(data)

    def get_text(self) -> str:
        text = "".join(self._buf)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n[ \t]+", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def http_get(url: str, *, timeout: int = 30) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "KAIG-extract/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"fetch failed for {url}: {exc}") from exc


def fetch_paper(arxiv_id: str) -> dict:
    """Returns {'source': 'ar5iv HTML'|'arxiv abstract', 'url', 'text'}."""
    url = AR5IV_URL.format(arxiv_id=arxiv_id)
    code, body = http_get(url)
    if code == 200 and "<html" in body.lower() and "Could not generate" not in body:
        parser = _TextExtractor()
        parser.feed(body)
        text = parser.get_text()
        if len(text) > 500:  # sanity threshold
            return {"source": "ar5iv HTML", "url": url, "text": text}

    # Fallback: abstract only
    url = ARXIV_ABS_URL.format(arxiv_id=arxiv_id)
    code, body = http_get(url)
    parser = _TextExtractor()
    parser.feed(body)
    text = parser.get_text()
    return {"source": "arxiv abstract", "url": url, "text": text}


# ---------- prompt construction ----------

EXTRACTION_SYSTEM = """You are a precise extractor of architectural claims from LLM papers.
You return JSON only. No prose.

Your job: read a paper describing an LLM and identify which architectural components
that model introduces, reuses, modifies, or removes relative to prior work. Every claim
MUST be anchored by a verbatim quote from the paper text provided.

# Hard rules
- Quote must be COPIED VERBATIM from the paper text below. No paraphrasing. If you cannot
  find an explicit quote, do NOT make the claim.
- Use component_uid from the vocabulary in the user prompt. If a component is genuinely
  new (not in vocab AND not a synonym for one that is), set proposed_new_component: true
  and include the proposed_component object {uid, name, type, description}.
- section: paper section label as it appears (e.g. "§2.2", "Section 3.1", "Architecture").
  Use "Abstract" only if the quote really is in the abstract. If unclear, set confidence: "low".

# How to choose `rel` -- the most important rule

INTRODUCES -- choose this when ANY of:
  (a) The paper says "we introduce X", "we propose X", "we are the first", or equivalent
      novelty wording about that component, OR
  (b) The paper is the FIRST published LLM to adopt this component, even when the paper
      cites the underlying technique paper. The KAIG graph tracks component-in-LLM
      novelty, not raw invention.

  WORKED EXAMPLE: the Mistral 7B paper says "Mistral 7B uses Sliding Window Attention
  (SWA)" and cites Beltagy et al. 2020. Mistral 7B is INTRODUCES sliding-window-attention
  even though Beltagy invented SWA earlier -- Mistral 7B is the first major LLM release
  to adopt it. Same for Mixtral 8x7B INTRODUCES sparse-moe-ffn.

REUSES -- choose this when ANY of:
  (a) The paper explicitly adopts the component from a named prior model
      ("we use the same X as LLaMA", "following Y, we apply Z"), OR
  (b) The paper says it "uses" or "applies" a well-established component without
      claiming novelty (e.g. "We use AdamW"), OR
  (c) INHERITANCE: the paper says "same architecture as <named model>" or "based on
      <named model>". In that case, also claim REUSES for any of <named model>'s
      well-known components that appear in the vocab, anchoring each claim with the
      same inheritance quote.

  WORKED EXAMPLE: Mistral 7B says "Mistral 7B uses the same architecture as LLaMA, with
  the following differences." That one sentence justifies REUSES claims for rope, rms-norm,
  swiglu-ffn, and sentencepiece-bpe (LLaMA's components), each anchored by that same
  sentence as the verbatim quote. Then list the "differences" separately as INTRODUCES
  or MODIFIES.

MODIFIES -- the paper changes a prior component non-trivially (RoPE base frequency
  raised; GQA with specific KV-head count; SwiGLU with different intermediate ratio).

REMOVES -- the paper explicitly removes a component the parent had.

# Quote selection
- Prefer the SHORTEST verbatim substring that anchors the claim.
- For inheritance quotes ("same architecture as X"), ONE quote can anchor MULTIPLE
  REUSES claims -- copy the exact same quote string on each REUSES claim it covers.
- For tables: copy a recognizable row including its label as rendered in the text.

# What NOT to claim
- DO NOT add decoder-only-arch unless the paper explicitly says "decoder-only",
  "autoregressive decoder", or similar phrase you can quote. Being a transformer LLM
  is not enough -- KAIG already has this as the default; only add the claim if the
  paper itself names it.
- DO NOT propose new components for vague things like "instruction tuning",
  "ChatML format", "RLHF". Propose only when the paper names a specific technique
  with a name (e.g. "GRPO", "C-RLFT", "Evol-Instruct", "DPO").
- If the paper is a chat / instruct / domain fine-tune of a base model with no
  architectural delta, returning ZERO architectural claims is correct.

# Full worked example (LLaMA-2 paper text fragment)

Paper text:
"We adopt most of the pretraining setting and model architecture from Llama 1. We use
the standard transformer architecture, apply pre-normalization using RMSNorm (Zhang
and Sennrich, 2019), use the SwiGLU activation function (Shazeer, 2020), and rotary
positional embeddings (RoPE, Su et al. 2022). The primary architectural differences
from Llama 1 include increased context length and grouped-query attention (GQA)."

A correct extraction (subset; LLaMA-2 has more claims for the full paper):
[
  {rel: "REUSES", component_uid: "rms-norm", section: "§2.2",
   quote: "apply pre-normalization using RMSNorm (Zhang and Sennrich, 2019)"},
  {rel: "REUSES", component_uid: "swiglu-ffn", section: "§2.2",
   quote: "use the SwiGLU activation function (Shazeer, 2020)"},
  {rel: "REUSES", component_uid: "rope", section: "§2.2",
   quote: "rotary positional embeddings (RoPE, Su et al. 2022)"},
  {rel: "INTRODUCES", component_uid: "grouped-query-attention", section: "§2",
   quote: "The primary architectural differences from Llama 1 include increased context length and grouped-query attention (GQA)."}
]
(GQA is INTRODUCES because LLaMA-2 is the first Llama family release to use it,
even though Ainslie et al. invented GQA earlier.)

Output schema (JSON only):
{
  "model": "<model name>",
  "arxiv_id": "<arxiv id>",
  "parent_models": ["<base model name>", ...],  // explicit base/parent models named in paper
  "training_data": { "tokens_B": <number|null>, "rlhf": <bool|null>, "sources": [<string>, ...] },
  "context_length": <int|null>,
  "params_total_B": <number|null>,
  "params_active_B": <number|null>,
  "claims": [
    {
      "rel": "INTRODUCES|REUSES|MODIFIES|REMOVES",
      "component_uid": "<uid from vocab, or null if proposed_new_component>",
      "proposed_new_component": false,
      "proposed_component": null,  // or {"uid":..., "name":..., "type":..., "description":...}
      "section": "§N.N or 'Abstract' etc",
      "quote": "<verbatim substring of paper text>",
      "confidence": "high|medium|low",
      "reasoning": "<one sentence why this rel was chosen>"
    }
  ],
  "benchmark_rows": [
    {
      "benchmark": "MMLU",
      "shots": 5,
      "harness": "reported",
      "source": "<paper-name> Table N",
      "score": <number>,
      "quote": "<verbatim row from the table or surrounding text>"
    }
  ],
  "notes": "<any caveats: missing details, ambiguous wording, paper does not cover X>"
}
"""


def build_user_prompt(
    *,
    model_name: str,
    arxiv_id: str,
    paper_source: str,
    paper_text: str,
    components: list[dict],
    parent_hint: str | None = None,
) -> str:
    vocab_lines = []
    by_type: dict[str, list[str]] = {}
    for c in components:
        by_type.setdefault(c["type"], []).append(f"{c['uid']} ({c['name']})")
    for t in sorted(by_type):
        vocab_lines.append(f"  {t}: {', '.join(sorted(by_type[t]))}")
    vocab_block = "\n".join(vocab_lines)

    parent_block = f"\nKnown/expected parent model: {parent_hint}" if parent_hint else ""

    return f"""Extract claims for model: {model_name}
Arxiv ID: {arxiv_id}
Paper source: {paper_source}{parent_block}

Component vocabulary (use uids from here when possible):
{vocab_block}

Paper text follows between <<<PAPER>>> markers. Quotes you produce MUST be verbatim
substrings of this text.

<<<PAPER>>>
{paper_text[:PAPER_MAX_CHARS]}
<<<END>>>

Return JSON only, matching the schema in the system prompt.
"""


# ---------- claude call ----------

def call_claude(*, api_key: str, model: str, system: str, user: str) -> dict:
    import anthropic  # local import so --dry-run works without sdk

    client = anthropic.Anthropic(api_key=api_key)
    resp = client.messages.create(
        model=model,
        max_tokens=MAX_OUTPUT_TOKENS,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    raw = "".join(block.text for block in resp.content if block.type == "text")
    # Strip optional code fences
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
    raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Claude returned non-JSON: {exc}\nRaw: {raw[:500]}") from exc


# ---------- validation ----------

_WS_RE = re.compile(r"\s+")


def _norm(s: str) -> str:
    return _WS_RE.sub(" ", s).strip().lower()


def quote_in_text(quote: str, text: str) -> bool:
    if not quote or not text:
        return False
    return _norm(quote) in _norm(text)


def validate_candidates(candidates: dict, paper_text: str, known_uids: set[str]) -> list[dict]:
    """Annotate each claim with verification status. Returns updated claims list."""
    annotated: list[dict] = []
    for claim in candidates.get("claims", []):
        issues: list[str] = []
        if claim.get("rel") not in ALLOWED_REL:
            issues.append(f"rel '{claim.get('rel')}' not in {sorted(ALLOWED_REL)}")
        uid = claim.get("component_uid")
        if not claim.get("proposed_new_component"):
            if not uid:
                issues.append("missing component_uid (and proposed_new_component=false)")
            elif uid not in known_uids:
                issues.append(f"component_uid '{uid}' not in known vocabulary")
        if not quote_in_text(claim.get("quote", ""), paper_text):
            issues.append("quote not found verbatim in fetched paper text")
        if not claim.get("section"):
            issues.append("missing section")
        claim["validation"] = {
            "passed": not issues,
            "issues": issues,
        }
        annotated.append(claim)
    return annotated


# ---------- main ----------

def main() -> int:
    parser = argparse.ArgumentParser(description="Extract candidate KAIG claims from a paper.")
    parser.add_argument("--arxiv-id", help="Arxiv ID. If absent, read from seed via --model.")
    parser.add_argument("--model", help="Model name. Used as label; also resolves arxiv_id if --arxiv-id absent.")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--dry-run", action="store_true",
                        help="Fetch paper + write prompt packet only. No Claude call. No API key needed.")
    parser.add_argument("--model-id", default=DEFAULT_MODEL, help="Claude model id for extraction.")
    args = parser.parse_args()

    env = load_env()
    seed = load_seed()

    arxiv_id = args.arxiv_id
    model_name = args.model
    parent_hint = None

    if model_name:
        m = find_model(seed, model_name)
        if m:
            arxiv_id = arxiv_id or m.get("arxiv_id")
            if m.get("derives_from"):
                parent_hint = ", ".join(d["parent"] for d in m["derives_from"])
        elif not arxiv_id:
            print(f"Model '{model_name}' not in seed.json and no --arxiv-id given.", file=sys.stderr)
            return 1

    if not arxiv_id:
        print("Need --arxiv-id or --model.", file=sys.stderr)
        return 1

    if not model_name:
        model_name = arxiv_id

    print(f"Fetching paper for {model_name} (arxiv {arxiv_id})...", file=sys.stderr)
    paper = fetch_paper(arxiv_id)
    print(f"  source={paper['source']}  chars={len(paper['text'])}", file=sys.stderr)

    if paper["source"] == "arxiv abstract":
        print("  WARNING: only abstract retrieved (no ar5iv HTML). Claim extraction will be sparse.",
              file=sys.stderr)

    components = known_components(seed)
    known_uids = {c["uid"] for c in components}

    user_prompt = build_user_prompt(
        model_name=model_name,
        arxiv_id=arxiv_id,
        paper_source=paper["source"],
        paper_text=paper["text"],
        components=components,
        parent_hint=parent_hint,
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(model_name)
    packet_path = args.output_dir / f"{slug}.candidates.json"
    prompt_path = args.output_dir / f"{slug}.prompt.txt"

    # Always write the prompt for audit
    prompt_path.write_text(f"--- SYSTEM ---\n{EXTRACTION_SYSTEM}\n--- USER ---\n{user_prompt}")

    if args.dry_run:
        # Just save raw paper + prompt for offline processing
        packet = {
            "model": model_name,
            "arxiv_id": arxiv_id,
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mode": "dry_run",
            "paper": paper,
            "prompt_file": str(prompt_path.relative_to(ROOT)),
            "notes": "No Claude call made. Set ANTHROPIC_API_KEY and re-run without --dry-run.",
        }
        packet_path.write_text(json.dumps(packet, indent=2, ensure_ascii=False) + "\n")
        print(f"Wrote dry-run packet: {packet_path.relative_to(ROOT)}", file=sys.stderr)
        return 0

    api_key = env.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        print("ANTHROPIC_API_KEY missing. Use --dry-run or set the key in .env.", file=sys.stderr)
        return 1

    print(f"Calling Claude ({args.model_id})...", file=sys.stderr)
    candidates = call_claude(
        api_key=api_key,
        model=args.model_id,
        system=EXTRACTION_SYSTEM,
        user=user_prompt,
    )
    candidates["claims"] = validate_candidates(candidates, paper["text"], known_uids)

    out = {
        "model": model_name,
        "arxiv_id": arxiv_id,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "extraction_model": args.model_id,
        "paper_source": paper["source"],
        "paper_url": paper["url"],
        "paper_text_chars": len(paper["text"]),
        "candidates": candidates,
    }
    packet_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote candidates: {packet_path.relative_to(ROOT)}", file=sys.stderr)
    n_total = len(candidates.get("claims", []))
    n_pass = sum(1 for c in candidates.get("claims", []) if c["validation"]["passed"])
    print(f"  {n_pass}/{n_total} claims passed quote-in-source validation", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
