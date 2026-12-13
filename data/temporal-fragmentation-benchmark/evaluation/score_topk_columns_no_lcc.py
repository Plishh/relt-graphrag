"""Score one saved top-k run with the benchmark diagnostic columns."""

import argparse
import json
import os
from pathlib import Path

from openai import OpenAI


ROOT = Path(__file__).parents[1]
CASES = {
    query["query_id"]: query
    for line in (ROOT / "evaluation/cases.jsonl").read_text().splitlines()
    if line.strip()
    for query in json.loads(line)["queries"]
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--entity-k", type=int, required=True)
    parser.add_argument("--relationship-k", type=int, required=True)
    args = parser.parse_args()

    run_dir = ROOT / "evaluation" / "topk-sweep-no-lcc" / (
        f"entity-k{args.entity_k}_relationship-k{args.relationship_k}"
    )
    input_path = run_dir / "results.jsonl"
    output_path = run_dir / "results_columns.jsonl"
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    scored = []
    for line in input_path.read_text().splitlines():
        result = json.loads(line)
        gold = CASES[result["query_id"]]
        prompt = {
            "question": gold["question"],
            "as_of": gold["as_of"],
            "gold_answer": gold["gold_answer"],
            "answer_aliases": gold.get("answer_aliases", []),
            "gold_path": gold["gold_path"],
            "historical_facts_that_must_not_answer": gold.get(
                "historical_facts_that_must_not_answer", []
            ),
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
        keys = (
            "answer_match", "hop_1_correct", "hop_2_correct", "gold_path_retrieved",
            "temporal_correct", "stale_fact_used", "unsupported_answer",
        )
        scored.append({
            "case_id": result["case_id"],
            "query_id": result["query_id"],
            "gold_answer": gold["gold_answer"],
            "answer": result["answer"],
            **{key: bool(columns.get(key, False)) for key in keys},
        })
    output_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in scored) + "\n")
    summary_path = run_dir / "summary.json"
    summary = json.loads(summary_path.read_text())
    for key in (
        "answer_match", "hop_1_correct", "hop_2_correct", "gold_path_retrieved",
        "temporal_correct", "stale_fact_used", "unsupported_answer",
    ):
        summary[key] = sum(row[key] for row in scored)
    summary["diagnostic_results"] = str(output_path)
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    sweep_path = ROOT / "evaluation" / "topk-sweep-no-lcc" / "sweep_summary.json"
    sweep = json.loads(sweep_path.read_text()) if sweep_path.exists() else []
    sweep = [row for row in sweep if not (
        row.get("entity_k") == args.entity_k and row.get("relationship_k") == args.relationship_k
    )]
    sweep.append(summary)
    sweep_path.write_text(json.dumps(sweep, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
