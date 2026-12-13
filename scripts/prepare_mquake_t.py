"""Prepare MQuAKE-T records as GraphRAG JSONL documents."""

import argparse
import json
from pathlib import Path


def format_triples(triples: list[list[str]]) -> str:
    """Turn labeled Wikidata triples into readable fact statements."""
    lines = []
    for triple in triples:
        if len(triple) != 3:
            continue
        subject, relation, obj = triple
        lines.append(f"{subject} — {relation} — {obj}.")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--phase", choices=["pre", "post", "combined"], default="post")
    args = parser.parse_args()

    records = json.loads(args.input.read_text(encoding="utf-8"))
    if args.limit is not None:
        records = records[: args.limit]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as output:
        for record in records:
            orig = record.get("orig", {})
            if args.phase == "pre":
                facts = format_triples(orig.get("triples_labeled", []))
                state_label = "Pre-update"
            elif args.phase == "combined":
                original = format_triples(orig.get("triples_labeled", []))
                updated = format_triples(orig.get("new_triples_labeled", []))
                facts = f"{original}\n{updated}"
                state_label = ""
            else:
                updated = orig.get("new_triples_labeled", [])
                facts = format_triples(updated)
                state_label = "Post-update"
            if not facts:
                continue
            document = {
                "id": str(record["case_id"]),
                "title": f"MQuAKE-T case {record['case_id']}",
                "text": (f"{state_label} temporal knowledge facts:\n" if state_label else "") + facts,
            }
            output.write(json.dumps(document, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
