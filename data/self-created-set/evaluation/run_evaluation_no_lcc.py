"""Run the self-created-set queries against a GraphRAG index."""

import asyncio
import json
import os
import re
from pathlib import Path

import pandas as pd
from openai import OpenAI

import graphrag.api as api
from graphrag.config.load_config import load_config


ROOT = Path(__file__).parents[1]
RUN_ROOT = ROOT / "graphrag-run-no-lcc"
CASES = ROOT / "evaluation" / "cases.jsonl"
OUT = ROOT / "evaluation" / "results-no-lcc.jsonl"


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def load_cases() -> list[dict]:
    return [json.loads(line) for line in CASES.read_text().splitlines() if line.strip()]


def load_table(name: str) -> pd.DataFrame:
    return pd.read_parquet(RUN_ROOT / "output" / f"{name}.parquet")


def serialise_context(context: object) -> str:
    if isinstance(context, dict):
        parts = []
        for key, value in context.items():
            if isinstance(value, pd.DataFrame):
                parts.append(f"[{key}]\n{value.head(30).to_json(orient='records')}")
            else:
                parts.append(f"[{key}]\n{value}")
        return "\n\n".join(parts)
    if isinstance(context, list):
        return "\n\n".join(serialise_context(item) for item in context)
    return str(context)


def answer_hit(answer: str, query: dict) -> bool:
    text = norm(answer)
    candidates = [query["gold_answer"], *query.get("answer_aliases", [])]
    return any(norm(candidate) in text for candidate in candidates)


def complete_multi_answer(answer: str, query: dict) -> bool:
    gold = norm(query["gold_answer"])
    if " and " not in gold:
        return answer_hit(answer, query)
    return all(part in norm(answer) for part in gold.split(" and "))


def judge(client: OpenAI, query: dict, answer: str, context: str) -> dict:
    prompt = {
        "question": query["question"],
        "as_of": query["as_of"],
        "gold_answer": query["gold_answer"],
        "answer_aliases": query.get("answer_aliases", []),
        "gold_path": query["gold_path"],
        "historical_facts_that_must_not_answer": query.get(
            "historical_facts_that_must_not_answer", []
        ),
        "generated_answer": answer,
        "retrieved_context": context[:18000],
    }
    system = (
        "You are a strict evaluator for a temporal multi-hop GraphRAG benchmark. "
        "Return JSON only. Judge the answer against the gold answer and path. "
        "A response is temporally correct only if it answers for the requested as_of date. "
        "Mark stale_evidence_used if the answer relies on a forbidden historical fact. "
        "Use score 4=fully correct, 3=correct but weakly supported, 2=partial, "
        "1=mostly wrong but relevant, 0=wrong/unsupported."
    )
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
        ],
    )
    return json.loads(response.choices[0].message.content or "{}")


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


def main() -> None:
    config = load_config(root_dir=RUN_ROOT)
    tables = {name: load_table(name) for name in (
        "entities", "communities", "community_reports", "text_units", "relationships"
    )}
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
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
                "answer": answer,
                "retrieved_context": context,
                "deterministic_answer_hit": answer_hit(answer, query),
                "deterministic_complete_answer": complete_multi_answer(answer, query),
                "judge": judge(client, query, answer, context),
            }
            results.append(result)
            OUT.write_text("\n".join(json.dumps(item, ensure_ascii=False) for item in results) + "\n")
            print(query["query_id"], result["deterministic_answer_hit"], result["judge"])

    scores = [item["judge"].get("score", 0) for item in results]
    print(json.dumps({
        "queries": len(results),
        "deterministic_hits": sum(item["deterministic_answer_hit"] for item in results),
        "complete_answers": sum(item["deterministic_complete_answer"] for item in results),
        "judge_4_rate": sum(score == 4 for score in scores) / len(scores),
        "judge_mean": sum(scores) / len(scores),
        "results": str(OUT),
    }, indent=2))


if __name__ == "__main__":
    main()
