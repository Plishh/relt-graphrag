"""Run a local-search top-k sweep against the no-LCC GraphRAG index.

The index, embeddings, prompts, and evaluation cases are held constant. Only
the local-search entity and relationship budgets are changed per run.
"""

import argparse
import asyncio
import json
import os
from pathlib import Path

import pandas as pd
from openai import OpenAI

import graphrag.api as api
from graphrag.config.load_config import load_config

from run_evaluation_no_lcc import (
    answer_hit,
    complete_multi_answer,
    judge,
    load_cases,
    serialise_context,
)


ROOT = Path(__file__).parents[1]
RUN_ROOT = ROOT / "graphrag-run-no-lcc"
EVALUATION_ROOT = ROOT / "evaluation" / "topk-sweep-no-lcc"

CONFIGS = [
    (1, 1),
    (3, 1),
    (5, 1),
    (5, 2),
    (5, 3),
    (10, 1),
    (10, 2),
    (10, 3),
]


def load_tables() -> dict[str, pd.DataFrame]:
    return {
        name: pd.read_parquet(RUN_ROOT / "output" / f"{name}.parquet")
        for name in (
            "entities",
            "communities",
            "community_reports",
            "text_units",
            "relationships",
        )
    }


async def run_query(config, tables: dict[str, pd.DataFrame], question: str):
    return await api.local_search(
        config=config,
        entities=tables["entities"],
        communities=tables["communities"],
        community_reports=tables["community_reports"],
        text_units=tables["text_units"],
        relationships=tables["relationships"],
        covariates=None,
        community_level=2,
        response_type="Single Sentence",
        query=question,
    )


def run_one(
    entity_k: int,
    relationship_k: int,
    base_config,
    tables: dict[str, pd.DataFrame],
    client: OpenAI,
) -> dict:
    config = base_config.model_copy(deep=True)
    config.local_search.top_k_entities = entity_k
    config.local_search.top_k_relationships = relationship_k

    run_dir = EVALUATION_ROOT / f"entity-k{entity_k}_relationship-k{relationship_k}"
    run_dir.mkdir(parents=True, exist_ok=True)
    output_path = run_dir / "results.jsonl"

    results = []
    for case in load_cases():
        for query in case["queries"]:
            prompt = f"{query['question']}\nAnswer as of {query['as_of']}."
            answer, context_data = asyncio.run(run_query(config, tables, prompt))
            answer = str(answer)
            context = serialise_context(context_data)
            result = {
                "case_id": case["case_id"],
                "query_id": query["query_id"],
                "question": query["question"],
                "as_of": query["as_of"],
                "entity_k": entity_k,
                "relationship_k": relationship_k,
                "answer": answer,
                "retrieved_context": context,
                "deterministic_answer_hit": answer_hit(answer, query),
                "deterministic_complete_answer": complete_multi_answer(answer, query),
                "judge": judge(client, query, answer, context),
            }
            results.append(result)
            output_path.write_text(
                "\n".join(json.dumps(item, ensure_ascii=False) for item in results) + "\n"
            )
            print(
                f"[{entity_k},{relationship_k}] {query['query_id']} "
                f"hit={result['deterministic_answer_hit']} judge={result['judge']}"
            )

    scores = [item["judge"].get("score", 0) for item in results]
    summary = {
        "entity_k": entity_k,
        "relationship_k": relationship_k,
        "queries": len(results),
        "deterministic_hits": sum(item["deterministic_answer_hit"] for item in results),
        "complete_answers": sum(item["deterministic_complete_answer"] for item in results),
        "judge_4_count": sum(score == 4 for score in scores),
        "judge_mean": sum(scores) / len(scores),
        "results": str(output_path),
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (run_dir / "config.json").write_text(
        json.dumps(
            {
                "index": str(RUN_ROOT),
                "use_lcc": False,
                "entity_k": entity_k,
                "relationship_k": relationship_k,
                "text_unit_prop": config.local_search.text_unit_prop,
                "community_prop": config.local_search.community_prop,
                "max_context_tokens": config.local_search.max_context_tokens,
            },
            indent=2,
        )
        + "\n"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--only",
        nargs=2,
        type=int,
        metavar=("ENTITY_K", "RELATIONSHIP_K"),
        help="Run one pair instead of the full sweep.",
    )
    args = parser.parse_args()

    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set")

    base_config = load_config(root_dir=RUN_ROOT)
    tables = load_tables()
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    configs = [tuple(args.only)] if args.only else CONFIGS

    summaries = [run_one(*pair, base_config, tables, client) for pair in configs]
    EVALUATION_ROOT.mkdir(parents=True, exist_ok=True)
    (EVALUATION_ROOT / "sweep_summary.json").write_text(
        json.dumps(summaries, indent=2) + "\n"
    )
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    main()
