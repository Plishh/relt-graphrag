"""Evaluate an unlabeled combined GraphRAG index with MQuAKE-CF metrics."""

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
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.lower())).strip()


def matches(response: str, answers: list[str]) -> bool:
    normalized_response = normalize(response)
    return any(normalize(answer) in normalized_response for answer in answers if answer)


def gold_answers(record: dict[str, Any], item: dict[str, Any]) -> list[str]:
    return [item["answer"], *item.get("answer_alias", [])]


async def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    load_dotenv(args.env)
    config = load_config(root_dir=args.root)
    if args.top_k_entities is not None:
        config.local_search.top_k_entities = args.top_k_entities
    if args.top_k_relationships is not None:
        config.local_search.top_k_relationships = args.top_k_relationships
    if args.max_context_tokens is not None:
        config.local_search.max_context_tokens = args.max_context_tokens
    frames = _resolve_output_files(
        config=config,
        output_list=["communities", "community_reports", "text_units", "relationships", "entities"],
        optional_list=["covariates"],
    )
    records = json.loads(args.dataset.read_text(encoding="utf-8"))
    if args.limit is not None:
        records = records[: args.limit]

    results = []
    edit_correct = edit_total = 0
    instance_correct = multihop_correct = 0
    request_gate = asyncio.Semaphore(args.concurrency)

    async def ask(query: str) -> str:
        if args.as_of is not None:
            query = f"{query}\nAnswer using facts valid as of {args.as_of}."
        async with request_gate:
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
                query=query,
            )
        return str(response)

    for index, record in enumerate(records, start=1):
        single_items = record["new_single_hops"]
        rewrite_items = record["requested_rewrite"]
        question_items = record["questions"]
        single_responses, edit_responses, multihop_responses = await asyncio.gather(
            asyncio.gather(*(ask(item["question"]) for item in single_items)),
            asyncio.gather(*(ask(rewrite["prompt"].format(rewrite["subject"])) for rewrite in rewrite_items)),
            asyncio.gather(*(ask(question) for question in question_items)),
        )

        single_results = []
        for item, response in zip(single_items, single_responses):
            answers = gold_answers(record, item)
            single_results.append({"question": item["question"], "gold": answers, "response": response, "correct": matches(response, answers)})

        edit_results = []
        for rewrite, response in zip(rewrite_items, edit_responses):
            query = rewrite["prompt"].format(rewrite["subject"])
            answer = rewrite["target_new"]["str"]
            edit_results.append({"query": query, "gold": answer, "response": response, "correct": matches(response, [answer])})

        multihop_results = []
        answers = [record["new_answer"], *record.get("new_answer_alias", [])]
        for question, response in zip(question_items, multihop_responses):
            multihop_results.append({"question": question, "gold": answers, "response": response, "correct": matches(response, answers)})

        edit_total += len(edit_results)
        edit_correct += sum(item["correct"] for item in edit_results)
        instance_is_correct = all(item["correct"] for item in single_results)
        multihop_is_correct = any(item["correct"] for item in multihop_results)
        instance_correct += instance_is_correct
        multihop_correct += multihop_is_correct
        results.append({"case_id": record["case_id"], "edit_wise": edit_results, "instance_wise_correct": instance_is_correct, "single_hops": single_results, "multi_hop_correct": multihop_is_correct, "multi_hop": multihop_results})
        print(f"[{index}/{len(records)}] case {record['case_id']}: multi-hop={multihop_is_correct}")

    count = len(records)
    return {
        "dataset": "MQuAKE-CF-3k-v2",
        "instances": count,
        "metrics": {
            "edit_wise_success_rate": edit_correct / edit_total if edit_total else 0.0,
            "instance_wise_accuracy": instance_correct / count if count else 0.0,
            "multi_hop_accuracy": multihop_correct / count if count else 0.0,
        },
        "counts": {"edits_correct": edit_correct, "edits_total": edit_total, "instances_correct": instance_correct, "multi_hop_instances_correct": multihop_correct},
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("data/mquake-cf-combined-unlabeled-all"))
    parser.add_argument("--dataset", type=Path, default=Path("data/mquake-cf/MQuAKE-CF-3k-v2.json"))
    parser.add_argument("--env", type=Path, default=Path(".env"))
    parser.add_argument("--output", type=Path, default=Path("data/mquake-cf-combined-unlabeled-all/mquake_cf_scores.json"))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--community-level", type=int, default=2)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument(
        "--as-of",
        type=int,
        default=None,
        help="Ask every evaluation query for facts valid as of this year.",
    )
    parser.add_argument("--top-k-entities", type=int, default=None)
    parser.add_argument("--top-k-relationships", type=int, default=None)
    parser.add_argument("--max-context-tokens", type=int, default=None)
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
