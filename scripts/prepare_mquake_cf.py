"""Prepare MQuAKE-CF records as time-aware GraphRAG documents."""

import argparse
import json
from pathlib import Path


def format_triples(triples: list[list[str]]) -> str:
    lines = []
    for triple in triples:
        if len(triple) == 3:
            subject, relation, obj = triple
            lines.append(f"{subject} — {relation} — {obj}.")
    return "\n".join(lines)


def temporal_snapshot(record: dict, year: int) -> str:
    """Render one dated MQuAKE-CF snapshot with explicit fact supersession."""
    orig = record["orig"]
    old_triples = orig.get("triples_labeled", [])
    new_triples = orig.get("new_triples_labeled", [])
    edited_indexes = set(orig.get("edit_triples_idx", []))

    lines = [f"Knowledge snapshot as of {year}."]
    if year == 2023:
        lines.extend(f"As of 2023, {format_triples([triple])}" for triple in old_triples)
        return "\n".join(lines)

    for index, new_triple in enumerate(new_triples):
        new_fact = format_triples([new_triple])
        if index in edited_indexes and index < len(old_triples):
            old_fact = format_triples([old_triples[index]])
            lines.append(
                f"As of 2026, {new_fact} This 2026 fact supersedes the 2023 fact: {old_fact}"
            )
        else:
            lines.append(f"As of 2026, {new_fact} This fact remains current from 2023.")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    records = json.loads(args.input.read_text(encoding="utf-8"))
    if args.limit is not None:
        records = records[: args.limit]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as output:
        for record in records:
            for year in (2023, 2026):
                output.write(
                    json.dumps(
                        {
                            "id": f"{record['case_id']}-{year}",
                            "title": f"MQuAKE-CF case {record['case_id']} snapshot {year}",
                            "text": temporal_snapshot(record, year),
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )


if __name__ == "__main__":
    main()
