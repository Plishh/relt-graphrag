"""Produce MQuAKE-style per-query diagnostic columns from saved results."""

import json
import os
from pathlib import Path

from openai import OpenAI


ROOT = Path(__file__).parents[1]
CASES = {q["query_id"]: q for line in (ROOT / "evaluation/cases.jsonl").read_text().splitlines() if line.strip() for q in [json.loads(line)][0]["queries"]}
INPUT = ROOT / "evaluation/results-no-lcc.jsonl"
OUTPUT = ROOT / "evaluation/results_columns_no_lcc.jsonl"


def main() -> None:
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    scored = []
    for line in INPUT.read_text().splitlines():
        result = json.loads(line)
        gold = CASES[result["query_id"]]
        prompt = {
            "question": gold["question"],
            "as_of": gold["as_of"],
            "gold_answer": gold["gold_answer"],
            "answer_aliases": gold.get("answer_aliases", []),
            "gold_path": gold["gold_path"],
            "historical_facts_that_must_not_answer": gold.get("historical_facts_that_must_not_answer", []),
            "generated_answer": result["answer"],
            "retrieved_context": result["retrieved_context"][:18000],
        }
        system = (
            "Evaluate this temporal multi-hop QA result. Return JSON only with exactly these "
            "boolean fields: answer_match, hop_1_correct, hop_2_correct, gold_path_retrieved, "
            "temporal_correct, stale_fact_used, unsupported_answer. "
            "answer_match means the final answer equals an accepted answer. "
            "hop_1_correct and hop_2_correct mean the first and second semantic reasoning hops "
            "are correctly used in the answer. gold_path_retrieved means all required gold facts "
            "are present in the retrieved context, even if the answer fails to use them. "
            "temporal_correct means the answer matches the requested as_of date. "
            "stale_fact_used means the answer relies on a forbidden historical fact. "
            "unsupported_answer means the answer asserts a fact not supported by the retrieved context."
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
        columns = json.loads(response.choices[0].message.content or "{}")
        scored.append({
            "case_id": result["case_id"],
            "query_id": result["query_id"],
            "gold_answer": gold["gold_answer"],
            "answer": result["answer"],
            **{key: bool(columns.get(key, False)) for key in (
                "answer_match", "hop_1_correct", "hop_2_correct", "gold_path_retrieved",
                "temporal_correct", "stale_fact_used", "unsupported_answer"
            )},
        })
    OUTPUT.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in scored) + "\n")
    print(json.dumps({
        "queries": len(scored),
        "answer_match": sum(row["answer_match"] for row in scored),
        "hop_1_correct": sum(row["hop_1_correct"] for row in scored),
        "hop_2_correct": sum(row["hop_2_correct"] for row in scored),
        "gold_path_retrieved": sum(row["gold_path_retrieved"] for row in scored),
        "temporal_correct": sum(row["temporal_correct"] for row in scored),
        "stale_fact_used": sum(row["stale_fact_used"] for row in scored),
        "unsupported_answer": sum(row["unsupported_answer"] for row in scored),
        "output": str(OUTPUT),
    }, indent=2))


if __name__ == "__main__":
    main()
