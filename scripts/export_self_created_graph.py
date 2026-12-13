"""Export generated GraphRAG entities and relationships as GraphML."""

import argparse
from pathlib import Path

import networkx as nx
import pandas as pd


DEFAULT_RUN_ROOT = Path(__file__).parents[1] / "data/self-created-set/graphrag-run"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "run_root",
        nargs="?",
        type=Path,
        default=DEFAULT_RUN_ROOT,
        help="GraphRAG run directory containing output/entities.parquet and relationships.parquet.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="GraphML output path. Defaults to <run_root>/output/graphrag.graphml.",
    )
    args = parser.parse_args()
    run_root = args.run_root.resolve()
    output = (args.output or run_root / "output/graphrag.graphml").resolve()

    entities = pd.read_parquet(run_root / "output/entities.parquet")
    relationships = pd.read_parquet(run_root / "output/relationships.parquet")
    graph = nx.DiGraph()
    for row in entities.itertuples(index=False):
        graph.add_node(
            row.title,
            id=str(row.id),
            type=str(row.type),
            description=str(row.description),
            degree=int(row.degree),
        )
    for row in relationships.itertuples(index=False):
        graph.add_edge(
            row.source,
            row.target,
            id=str(row.id),
            description=str(row.description),
            weight=float(row.weight),
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    nx.write_graphml(graph, output)
    print(f"wrote {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges to {output}")


if __name__ == "__main__":
    main()
