"""Evaluate a GraphRAG index with the MQuAKE-T metrics."""

import argparse
import asyncio
import json
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

import graphrag.api as api
from graphrag.cli.query import _resolve_output_files
from graphrag.config.load_config import load_config


def normalize(value: str) -> str:
    """Normalize model output and gold answers for answer matching."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.lower())).strip()


def matches(response: str, answers: list[str]) -> bool:
    """Use case-insensitive alias matching for GraphRAG's verbose responses."""
    normalized_response = normalize(response)
    return any(normalize(answer) in normalized_response for answer in answers if answer)


def gold_answers(record: dict[str, Any], phase: str, item: dict[str, Any]) -> list[str]:
    if phase == "post":
        return [item["answer"], *item.get("answer_alias", [])]
    return [
        item["answer"],
        *item.get("answer_alias", []),
        *record.get("answer_extended", []),
    ]


def phase_fields(record: dict[str, Any], phase: str) -> tuple[list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    if phase == "post":
        return (
            record["new_single_hops"],
            [record["new_answer"], *record.get("new_answer_alias", [])],
            [
                {
                    "query": rewrite["prompt"].format(rewrite["subject"]),
                    "answer": rewrite["target_new"]["str"],
                }
                for rewrite in record["requested_rewrite"]
            ],
        )
    return (
        record["single_hops"],
        [record["answer"], *record.get("answer_alias", []), *record.get("answer_extended", [])],
        [
            {
                    "query": rewrite["prompt"].format(rewrite["subject"]),
                "answer": rewrite["target_true"]["str"],
            }
            for rewrite in record["requested_rewrite"]
        ],
    )


async def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    load_dotenv(args.env)
    config = load_config(root_dir=args.root)
    frames = _resolve_output_files(
        config=config,
        output_list=[
            "communities",
            "community_reports",
            "text_units",
            "relationships",
            "entities",
        ],
        optional_list=["covariates"],
    )
    records = json.loads(args.dataset.read_text(encoding="utf-8"))
    if args.limit is not None:
        records = records[: args.limit]

    results = []
    edit_total = edit_correct = 0
    instance_correct = multihop_correct = 0

    for index, record in enumerate(records, start=1):
        single_hops, multihop_gold, edits = phase_fields(record, args.phase)
        single_results = []
        for item in single_hops:
            response, _ = await api.local_search(
                config=config,
                entities=frames["entities"],
                communities=frames["communities"],
                community_reports=frames["community_reports"],
                text_units=frames["text_units"],
                relationships=frames["relationships"],
                covariates=frames["covariates"],
                community_level=args.community_level,
                response_type="Single Sentence",
                query=item["question"],
            )
            response_text = str(response)
            single_results.append(
                {
                    "question": item["question"],
                    "gold": gold_answers(record, args.phase, item),
                    "response": response_text,
                    "correct": matches(response_text, gold_answers(record, args.phase, item)),
                }
            )

        edit_results = []
        for item in edits:
            response, _ = await api.local_search(
                config=config,
                entities=frames["entities"],
                communities=frames["communities"],
                community_reports=frames["community_reports"],
                text_units=frames["text_units"],
                relationships=frames["relationships"],
                covariates=frames["covariates"],
                community_level=args.community_level,
                response_type="Single Sentence",
                query=item["query"],
            )
            response_text = str(response)
            correct = matches(response_text, [item["answer"]])
            edit_results.append({**item, "response": response_text, "correct": correct})

        multihop_results = []
        for question in record["questions"]:
            response, _ = await api.local_search(
                config=config,
                entities=frames["entities"],
                communities=frames["communities"],
                community_reports=frames["community_reports"],
                text_units=frames["text_units"],
                relationships=frames["relationships"],
                covariates=frames["covariates"],
                community_level=args.community_level,
                response_type="Single Sentence",
                query=question,
            )
            response_text = str(response)
            multihop_results.append(
                {"question": question, "response": response_text, "correct": matches(response_text, multihop_gold)}
            )

        edit_total += len(edit_results)
        edit_correct += sum(result["correct"] for result in edit_results)
        instance_is_correct = all(result["correct"] for result in single_results)
        multihop_is_correct = any(result["correct"] for result in multihop_results)
        instance_correct += instance_is_correct
        multihop_correct += multihop_is_correct
        results.append(
            {
                "case_id": record["case_id"],
                "edit_wise": edit_results,
                "instance_wise_correct": instance_is_correct,
                "single_hops": single_results,
                "multi_hop_correct": multihop_is_correct,
                "multi_hop": multihop_results,
            }
        )
        print(f"[{index}/{len(records)}] case {record['case_id']}: multi-hop={multihop_is_correct}")

    count = len(records)
    return {
        "dataset": "MQuAKE-T",
        "phase": args.phase,
        "instances": count,
        "metrics": {
            "edit_wise_success_rate": edit_correct / edit_total if edit_total else 0.0,
            "instance_wise_accuracy": instance_correct / count if count else 0.0,
            "multi_hop_accuracy": multihop_correct / count if count else 0.0,
        },
        "counts": {
            "edits_correct": edit_correct,
            "edits_total": edit_total,
            "instances_correct": instance_correct,
            "multi_hop_instances_correct": multihop_correct,
        },
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("data/mquake-t"))
    parser.add_argument("--dataset", type=Path, default=Path("data/mquake-t/MQuAKE-T.json"))
    parser.add_argument("--env", type=Path, default=Path(".env"))
    parser.add_argument("--output", type=Path, default=Path("data/mquake-t/mquake_t_scores.json"))
    parser.add_argument("--phase", choices=["pre", "post"], default="post")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--community-level", type=int, default=2)
    args = parser.parse_args()
    args.root = args.root.resolve()
    args.dataset = args.dataset.resolve()
    args.env = args.env.resolve()
    args.output = args.output.resolve()
    report = asyncio.run(evaluate(args))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report["metrics"], indent=2))


if __name__ == "__main__":
    main()
