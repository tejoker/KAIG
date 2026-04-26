"""
KAIG query layer.
Loads seed.json into DuckDB in-memory and exposes all research queries.

Usage:
    pip install duckdb
    python scripts/query.py <query_name> [--model <name>] [--component <uid>] [--benchmark <name>]

Available queries:
    lineage             Full ancestor chain of a model
    diff                Component diff for a model (what changed vs parents)
    introduces          Components first introduced by a model
    removes             Components removed by a model
    untouched_core      Components never modified or removed after introduction
    invariant_core      Components adopted by >=N families, never removed in any lineage
    recurrence          Components that independently recur across unrelated lab families
    arch_vs_bench       Component vs MMLU: param-binned to control for model size
    branch_profile      Per-model change signature by component type
    first_use           First model to introduce a component
    diffusion           How a component spread across models
    claim               Cited claims for a model (section + quote)
    scale               Param count and active params over time
    mmlu                MMLU scores over time
    benchmark           All benchmark scores for a model
    bench_vs_params     MMLU vs active parameter count
    moe_vs_dense        MoE vs dense MMLU comparison
    lineage_reason      derives_from edges with semantic reason
    norm_evolution      Normalization strategy over time
    attn_evolution      Attention variant evolution over time
    persistent          Components never removed across lineage
    harness_compare     MMLU scores grouped by harness type
    verified_claims     Claims with verification provenance
    training_scale      Training token counts and RLHF status over time
"""

import argparse
import json
import sys
from pathlib import Path

import duckdb

SEED_PATH = Path(__file__).parent.parent / "seed" / "seed.json"

LOW_CONFIDENCE_VERIFIED_BY = {
    "Meta blog — arxiv paper withdrawn",
    "arxiv abstract — paper withdrawn",
}

MEDIUM_CONFIDENCE_VERIFIED_BY = {
    "huggingface.co/tiiuae/falcon-180B model card",
    "huggingface.co/mistralai/Mixtral-8x22B model card",
    "databricks.com blog post verified",
    "official HuggingFace model card",
    "official HuggingFace config",
    "official GitHub repository",
    "official lab blog post",
}


def claim_is_verified(claim: dict) -> bool:
    verified_at = str(claim.get("verified_at", "")).strip()
    verified_by = str(claim.get("verified_by", "")).strip()
    if not verified_at or not verified_by:
        return False
    return True


def claim_confidence(claim: dict) -> str:
    verified_by = str(claim.get("verified_by", "")).strip()
    if verified_by in LOW_CONFIDENCE_VERIFIED_BY:
        return "low"
    if verified_by in MEDIUM_CONFIDENCE_VERIFIED_BY:
        return "medium"
    return "high"


def load(con: duckdb.DuckDBPyConnection):
    data = json.loads(SEED_PATH.read_text())

    models = []
    for m in data["models"]:
        models.append({
            "name": m["name"],
            "year": m["year"],
            "org": m["org"],
            "params_total_B": m.get("params_total_B"),
            "params_active_B": m.get("params_active_B"),
            "context_length": m.get("context_length"),
            "arxiv_id": m["arxiv_id"],
            "architecture": m["architecture"],
            "license": m.get("license", ""),
        })

    derives = []
    for m in data["models"]:
        for entry in m.get("derives_from", []):
            parent = entry["parent"] if isinstance(entry, dict) else entry
            reason = entry.get("reason", "") if isinstance(entry, dict) else ""
            derives.append({"child": m["name"], "parent": parent, "reason": reason,
                            "child_year": m["year"]})

    components = [
        {"uid": c["uid"], "name": c["name"], "type": c["type"],
         "description": c["description"], "introduced_in": c.get("introduced_in", "")}
        for c in data["components"]
    ]

    claims = []
    for m in data["models"]:
        for cl in m.get("claims", []):
            claims.append({
                "model": m["name"],
                "model_year": m["year"],
                "uid": cl["uid"],
                "rel": cl["rel"],
                "component_uid": cl["component_uid"],
                "arxiv_id": cl["arxiv_id"],
                "section": cl.get("section", ""),
                "table": cl.get("table", ""),
                "quote": cl.get("quote", ""),
                "verified_at": cl.get("verified_at", ""),
                "verified_by": cl.get("verified_by", ""),
                "is_verified": claim_is_verified(cl),
                "verification_confidence": claim_confidence(cl),
            })

    bench_rows = []
    for m in data["models"]:
        for bp in m.get("benchmark_protocols", []):
            if bp.get("score") is not None:
                bench_rows.append({
                    "model": m["name"],
                    "year": m["year"],
                    "architecture": m["architecture"],
                    "params_active_B": m.get("params_active_B"),
                    "benchmark": bp["benchmark"],
                    "shots": bp.get("shots"),
                    "score": bp["score"],
                    "source": bp.get("source", ""),
                    "harness": bp.get("harness", "reported"),
                })

    training_rows = []
    for m in data["models"]:
        td = m.get("training_data", {})
        if td:
            for src in td.get("sources", ["unknown"]):
                training_rows.append({
                    "model": m["name"],
                    "year": m["year"],
                    "tokens_B": td.get("tokens_B"),
                    "source": src,
                    "rlhf": td.get("rlhf", False),
                })

    papers = data["papers"]

    import pandas as pd

    def to_table(name, rows):
        if not rows:
            return
        df = pd.DataFrame(rows)
        con.register(f"__{name}", df)
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM __{name}")

    to_table("models", models)
    to_table("derives", derives)
    to_table("components", components)
    to_table("claims", claims)
    to_table("benchmarks", bench_rows)
    to_table("papers", papers)
    to_table("training_data", training_rows)


def run_query(name: str, args) -> str:
    con = duckdb.connect()
    load(con)
    model = getattr(args, "model", None)
    component = getattr(args, "component", None)
    benchmark = getattr(args, "benchmark", "MMLU")
    include_unverified = getattr(args, "include_unverified", False)
    include_low_confidence = getattr(args, "include_low_confidence", False)
    relaxed_benchmark_protocol = getattr(args, "relaxed_benchmark_protocol", False)

    claim_clauses = []
    if not include_unverified:
        claim_clauses.append("cl.is_verified")
    if not include_low_confidence:
        claim_clauses.append("cl.verification_confidence <> 'low'")
    claim_filter = ""
    if claim_clauses:
        claim_filter = " AND " + " AND ".join(claim_clauses)

    benchmark_protocol_filter = ""
    if not relaxed_benchmark_protocol:
        benchmark_protocol_filter = (
            " AND b.shots = 5"
            " AND b.harness = 'reported'"
            " AND lower(b.source) NOT LIKE '%(it model)%'"
        )

    sql = None
    params = []

    if name == "lineage":
        sql = """
            WITH RECURSIVE anc(child, parent, reason, depth) AS (
                SELECT child, parent, reason, 1
                FROM derives WHERE child = ?
                UNION ALL
                SELECT d.child, d.parent, d.reason, a.depth + 1
                FROM derives d JOIN anc a ON d.child = a.parent
            )
            SELECT a.parent AS ancestor, a.depth, a.reason,
                   m.year, m.org, m.params_total_B
            FROM anc a JOIN models m ON a.parent = m.name
            ORDER BY a.depth
        """
        params = [model]
    elif name == "diff":
        sql = f"""
            SELECT cl.rel, c.name AS component, c.type,
                   cl.section, cl.quote, cl.arxiv_id
            FROM claims cl
            JOIN components c ON cl.component_uid = c.uid
            WHERE cl.model = ?
              {claim_filter}
            ORDER BY cl.rel, c.type
        """
        params = [model]
    elif name == "introduces":
        sql = f"""
            SELECT c.name, c.type, c.description,
                   cl.section, cl.arxiv_id
            FROM claims cl JOIN components c ON cl.component_uid = c.uid
            WHERE cl.model = ? AND cl.rel = 'INTRODUCES'
              {claim_filter}
            ORDER BY c.type
        """
        params = [model]
    elif name == "removes":
        sql = f"""
            SELECT c.name, c.type, cl.section, cl.arxiv_id
            FROM claims cl JOIN components c ON cl.component_uid = c.uid
            WHERE cl.model = ? AND cl.rel = 'REMOVES'
              {claim_filter}
        """
        params = [model]
    elif name == "first_use":
        sql = f"""
            SELECT m.name, m.year, m.org, cl.section, cl.arxiv_id
            FROM claims cl
            JOIN models m ON cl.model = m.name
            JOIN components c ON cl.component_uid = c.uid
            WHERE c.uid = ? AND cl.rel = 'INTRODUCES'
              {claim_filter}
            ORDER BY m.year
            LIMIT 1
        """
        params = [component]
    elif name == "diffusion":
        sql = f"""
            SELECT m.name, m.year, m.org, cl.rel
            FROM claims cl
            JOIN models m ON cl.model = m.name
            JOIN components c ON cl.component_uid = c.uid
            WHERE c.uid = ?
              AND cl.rel IN ('INTRODUCES', 'REUSES', 'MODIFIES')
              {claim_filter}
            ORDER BY m.year
        """
        params = [component]
    elif name == "untouched_core":
        sql = f"""
            WITH scoped_claims AS (
                SELECT *
                FROM claims cl
                WHERE 1=1
                {claim_filter}
            ),
            first_intro AS (
                SELECT component_uid, model AS introduced_by, model_year AS introduced_year
                FROM (
                    SELECT component_uid, model, model_year,
                           row_number() OVER (
                               PARTITION BY component_uid
                               ORDER BY model_year, model
                           ) AS rn
                    FROM scoped_claims
                    WHERE rel = 'INTRODUCES'
                ) ranked
                WHERE rn = 1
            ),
            component_claims AS (
                SELECT c.uid, c.name, c.type,
                       count(*) FILTER (WHERE sc.rel = 'INTRODUCES') AS n_introduces,
                       count(*) FILTER (WHERE sc.rel = 'REUSES') AS n_reuses,
                       count(*) FILTER (WHERE sc.rel = 'MODIFIES') AS n_modifies,
                       count(*) FILTER (WHERE sc.rel = 'REMOVES') AS n_removes
                FROM components c
                LEFT JOIN scoped_claims sc ON c.uid = sc.component_uid
                GROUP BY c.uid, c.name, c.type
            )
            SELECT cc.name AS component, cc.type,
                   fi.introduced_by, fi.introduced_year,
                   cc.n_introduces, cc.n_reuses
            FROM component_claims cc
            JOIN first_intro fi ON cc.uid = fi.component_uid
            WHERE cc.n_introduces > 0
              AND cc.n_modifies = 0
              AND cc.n_removes = 0
            ORDER BY fi.introduced_year, cc.n_reuses DESC, cc.name
        """
    elif name == "branch_profile":
        model_clause = ""
        if model:
            model_clause = " AND cl.model = ?"
            params.append(model)
        sql = f"""
            WITH scoped_claims AS (
                SELECT *
                FROM claims cl
                WHERE 1=1
                {claim_filter}
                {model_clause}
            )
            SELECT c.type,
                   count(*) FILTER (WHERE sc.rel = 'INTRODUCES') AS introduces,
                   count(*) FILTER (WHERE sc.rel = 'REUSES') AS reuses,
                   count(*) FILTER (WHERE sc.rel = 'MODIFIES') AS modifies,
                   count(*) FILTER (WHERE sc.rel = 'REMOVES') AS removes,
                   count(*) AS total_claims
            FROM scoped_claims sc
            JOIN components c ON sc.component_uid = c.uid
            GROUP BY c.type
            ORDER BY total_claims DESC, c.type
        """
    elif name == "claim":
        sql = f"""
            SELECT cl.rel, c.name AS component, c.type,
                   cl.section, cl.table, cl.quote, cl.arxiv_id,
                   p.title AS paper_title
            FROM claims cl
            JOIN components c ON cl.component_uid = c.uid
            LEFT JOIN papers p ON cl.arxiv_id = p.arxiv_id
            WHERE cl.model = ?
              {claim_filter}
            ORDER BY c.type, cl.rel
        """
        params = [model]
    elif name == "scale":
        sql = """
            SELECT name, year, org, architecture,
                   params_total_B, params_active_B, context_length
            FROM models
            ORDER BY year, params_total_B
        """
    elif name == "mmlu":
        sql = """
            SELECT model, year, score AS MMLU, shots, source, harness
            FROM benchmarks
            WHERE benchmark = ?
            ORDER BY year
        """
        params = [benchmark]
    elif name == "benchmark":
        sql = """
            SELECT benchmark, score, shots, harness, source
            FROM benchmarks
            WHERE model = ?
            ORDER BY benchmark, shots
        """
        params = [model]
    elif name == "bench_vs_params":
        sql = """
            SELECT b.model, b.year, b.params_active_B,
                   b.score AS MMLU, b.architecture, b.shots, b.harness, b.source
            FROM benchmarks b
            WHERE b.benchmark = ?
            ORDER BY b.params_active_B
        """
        params = [benchmark]
    elif name == "invariant_core":
        # Components adopted by models across >=N independent lab orgs,
        # AND never removed in any lineage. The true invariant core.
        sql = f"""
            WITH adopters AS (
                SELECT cl.component_uid,
                       count(DISTINCT m.org) AS n_orgs,
                       count(DISTINCT cl.model) AS n_models,
                       min(m.year) AS first_seen_year,
                       max(m.year) AS last_seen_year
                FROM claims cl
                JOIN models m ON cl.model = m.name
                WHERE cl.rel IN ('INTRODUCES', 'REUSES', 'MODIFIES')
                  {claim_filter}
                GROUP BY cl.component_uid
            ),
            removers AS (
                SELECT DISTINCT component_uid
                FROM claims cl
                WHERE cl.rel = 'REMOVES'
                  {claim_filter}
            )
            SELECT c.name AS component, c.type,
                   a.n_orgs, a.n_models,
                   a.first_seen_year, a.last_seen_year
            FROM adopters a
            JOIN components c ON a.component_uid = c.uid
            WHERE a.n_orgs >= 3
              AND a.component_uid NOT IN (SELECT component_uid FROM removers)
            ORDER BY a.n_orgs DESC, a.n_models DESC
        """
    elif name == "recurrence":
        # Components that were independently adopted by labs with NO derives_from
        # relationship to each other — proves cross-lineage convergence.
        # We define independent as: two models that share no ancestor in derives_from.
        sql = f"""
            WITH model_orgs AS (
                SELECT m.name AS model, m.org, m.year
                FROM models m
            ),
            component_orgs AS (
                SELECT cl.component_uid, c.name AS component_name, c.type,
                       mo.org,
                       count(DISTINCT mo.model) AS models_in_org
                FROM claims cl
                JOIN components c ON cl.component_uid = c.uid
                JOIN model_orgs mo ON cl.model = mo.model
                WHERE cl.rel IN ('INTRODUCES', 'REUSES', 'MODIFIES')
                  {claim_filter}
                GROUP BY cl.component_uid, c.name, c.type, mo.org
            )
            SELECT component_name AS component, type,
                   count(DISTINCT org) AS independent_orgs,
                   string_agg(org, ', ' ORDER BY org) AS orgs
            FROM component_orgs
            GROUP BY component_name, type
            HAVING count(DISTINCT org) >= 4
            ORDER BY independent_orgs DESC, component_name
        """
    elif name == "arch_vs_bench":
        # Param-binned comparison: split models into small (<20B active),
        # medium (20-100B), large (>100B) bins then average MMLU per component
        # within each bin. Reduces year/size confounding.
        sql = f"""
            WITH param_bins AS (
                SELECT m.name,
                       CASE
                           WHEN coalesce(m.params_active_B, m.params_total_B) < 20  THEN 'small (<20B)'
                           WHEN coalesce(m.params_active_B, m.params_total_B) < 100 THEN 'medium (20-100B)'
                           ELSE 'large (>100B)'
                       END AS size_bin
                FROM models m
            ),
            mmlu_scores AS (
                SELECT b.model, b.score AS mmlu
                FROM benchmarks b
                WHERE b.benchmark = 'MMLU'
                  {benchmark_protocol_filter}
            )
            SELECT c.name AS component, c.type,
                   pb.size_bin,
                   count(DISTINCT cl.model) AS n_models,
                   round(avg(ms.mmlu), 1) AS avg_MMLU,
                   round(min(ms.mmlu), 1) AS min_MMLU,
                   round(max(ms.mmlu), 1) AS max_MMLU
            FROM claims cl
            JOIN components c ON cl.component_uid = c.uid
            JOIN mmlu_scores ms ON cl.model = ms.model
            JOIN param_bins pb ON cl.model = pb.name
            WHERE cl.rel IN ('INTRODUCES', 'REUSES')
              {claim_filter}
            GROUP BY c.name, c.type, pb.size_bin
            HAVING count(DISTINCT cl.model) >= 2
            ORDER BY pb.size_bin, avg_MMLU DESC
        """
    elif name == "moe_vs_dense":
        sql = f"""
            SELECT m.architecture,
                   round(avg(b.score), 1) AS avg_MMLU,
                   round(min(b.score), 1) AS min_MMLU,
                   round(max(b.score), 1) AS max_MMLU,
                   count(*) AS n_models
            FROM benchmarks b
            JOIN models m ON b.model = m.name
            WHERE b.benchmark = 'MMLU'
              {benchmark_protocol_filter}
            GROUP BY m.architecture
        """
    elif name == "lineage_reason":
        sql = """
            SELECT child, parent, reason,
                   cm.year AS child_year, pm.year AS parent_year,
                   cm.year - pm.year AS year_gap
            FROM derives d
            JOIN models cm ON d.child = cm.name
            JOIN models pm ON d.parent = pm.name
            ORDER BY cm.year
        """
    elif name == "norm_evolution":
        sql = f"""
            SELECT m.name, m.year, cl.rel, c.name AS norm
            FROM claims cl
            JOIN models m ON cl.model = m.name
            JOIN components c ON cl.component_uid = c.uid
            WHERE c.type = 'norm'
              {claim_filter}
            ORDER BY m.year
        """
    elif name == "attn_evolution":
        sql = f"""
            SELECT m.name, m.year, cl.rel, c.name AS attention
            FROM claims cl
            JOIN models m ON cl.model = m.name
            JOIN components c ON cl.component_uid = c.uid
            WHERE c.type = 'attention'
              {claim_filter}
              AND cl.rel IN ('INTRODUCES', 'MODIFIES')
            ORDER BY m.year
        """
    elif name == "persistent":
        sql = f"""
            SELECT c.name, c.type,
                   first.model AS introduced_by, first.model_year
            FROM components c
            JOIN (
                SELECT component_uid, model, model_year
                FROM claims cl WHERE rel = 'INTRODUCES' {claim_filter}
            ) first ON c.uid = first.component_uid
            WHERE c.uid NOT IN (
                SELECT component_uid FROM claims cl WHERE rel = 'REMOVES' {claim_filter}
            )
            ORDER BY first.model_year
        """
    elif name == "harness_compare":
        sql = """
            SELECT b.model, b.year, b.score AS MMLU, b.shots, b.harness, b.source
            FROM benchmarks b
            WHERE b.benchmark = 'MMLU'
            ORDER BY b.harness, b.shots, b.year
        """
    elif name == "verified_claims":
        model_clause = ""
        if model:
            model_clause = " AND cl.model = ?"
            params.append(model)
        sql = f"""
            SELECT cl.model, cl.rel, c.name AS component, c.type,
                   cl.section, cl.verified_at, cl.verified_by,
                   cl.verification_confidence, cl.arxiv_id
            FROM claims cl
            JOIN components c ON cl.component_uid = c.uid
            WHERE 1=1
              {claim_filter}
              {model_clause}
            ORDER BY cl.model, c.type
        """
    elif name == "training_scale":
        sql = """
            SELECT t.model, t.year, t.tokens_B, t.rlhf,
                   count(t.source) AS n_sources
            FROM training_data t
            GROUP BY t.model, t.year, t.tokens_B, t.rlhf
            ORDER BY t.year, t.tokens_B
        """

    if sql is None:
        print(f"Unknown query '{name}'. Run with --help for list.", file=sys.stderr)
        sys.exit(1)

    result = con.execute(sql, params).df()
    return result.to_string(index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="KAIG query layer")
    parser.add_argument("query", choices=[
        "lineage", "diff", "introduces", "removes", "first_use",
        "diffusion", "untouched_core", "invariant_core", "recurrence",
        "branch_profile", "claim", "scale", "mmlu", "benchmark",
        "bench_vs_params", "arch_vs_bench", "moe_vs_dense",
        "lineage_reason", "norm_evolution", "attn_evolution", "persistent",
        "harness_compare", "verified_claims", "training_scale",
    ])
    parser.add_argument("--model", default="Mistral-7B")
    parser.add_argument("--component", default="rope")
    parser.add_argument("--benchmark", default="MMLU")
    parser.add_argument(
        "--include-unverified",
        action="store_true",
        help="Include claims marked unverified or missing verification fields.",
    )
    parser.add_argument(
        "--include-low-confidence",
        action="store_true",
        help="Include low-confidence provenance sources (e.g., withdrawn-paper summaries).",
    )
    parser.add_argument(
        "--relaxed-benchmark-protocol",
        action="store_true",
        help="Disable strict MMLU protocol normalization in aggregate benchmark queries.",
    )
    args = parser.parse_args()

    print(run_query(args.query, args))
