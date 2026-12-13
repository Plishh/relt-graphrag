# Temporal-and-Relational GraphRAG QA Set (`temporal-fragmentation-benchmark`)

## 1. Purpose and Scope

This dataset (`data/temporal-fragmentation-benchmark/`) is a **10-case temporal-and-relational multi-hop QA suite** (`C0001`–`C0010`) structured identically to [`data/self-created-set/`](file:///Users/lincoln/Documents/FYP/relt-graphrag/data/self-created-set), while expanding the difficulty matrix to test:

1. **Temporal reasoning:** Selecting facts valid at an explicit `as_of` date (`before`, `between`, and `after` updates) under $\text{active}(\text{fact}, t) := \text{valid\_from} \le t \land (\text{valid\_to is null} \lor t < \text{valid\_to})$ and resolving explicit supersession vs. multi-valued non-supersession.
2. **Relational reasoning across fragmented clusters:** Recovering and traversing 2-to-5 hop paths when evidence is distributed across 1 to 5 separate document clusters (`cluster_id`) alongside 0 to 4 structurally isomorphic distractor chains.

## 2. Directory Structure & Strict Separation Rule

```text
data/temporal-fragmentation-benchmark/
  README.md
  corpus/
    C0001/
      2018-05-14-event-02.txt
      2019-03-04-event-01.txt
      ...
    C0002/
      ...
    ...
    C0010/
      ...
  evaluation/
    cases.jsonl
    failure_categories.md
```

- **Only files under `corpus/` (`corpus/C0001/*.txt` through `corpus/C0010/*.txt`) may be provided to Microsoft GraphRAG indexing.**
- **Files under `evaluation/` (`evaluation/cases.jsonl` and `evaluation/failure_categories.md`) and this `README.md` must never be indexed by GraphRAG.**
- Every `.txt` file under `corpus/` has the exact same format as `data/self-created-set/`: an ISO date prefix in the filename, `Published: D Month YYYY` on line 1, and a single natural prose paragraph (80–200 words) stating the effective event date (`Effective YYYY-MM-DD`) and any superseded predecessor in plain English.

## 3. Case Overview (`C0001`–`C0010`)

Each line in [`evaluation/cases.jsonl`](file:///Users/lincoln/Documents/FYP/relt-graphrag/data/temporal-fragmentation-benchmark/evaluation/cases.jsonl) has the same top-level schema as `data/self-created-set/evaluation/cases.jsonl` (`case_id`, `title`, `pattern`, `ingest_order`, `queries`), with each query containing `query_id`, `question`, `as_of`, `gold_answer`, `answer_aliases`, `gold_path`, `historical_facts_that_must_not_answer`, and `expected_failure_mode_for_static_graph` (plus hop/cluster/interval metadata):

| Case | Hops | Supersessions | Clusters | Distractors | Cardinality | Chain Summary | Queries |
|---|---:|---:|---:|---:|---|---|---:|
| **C0001** | 2 | 1 | 2 | 1 | `single` | Aster Hale moves from Vaelen Quant (CEO Dorian Kestrel) to Northstar Dynamics (CEO Selene Vance) | 2 |
| **C0002** | 3 | 2 | 3 | 2 | `single` | Rhea Lin moves from Solstice Bioworks (HQ Oakhaven Reach, Mayor Gideon Marsh) to Asteria Labs (HQ Mistral Bay $\rightarrow$ Port Caden, Mayor Corinne Vael $\rightarrow$ Imani Vale) | 3 |
| **C0003** | 4 | 2 | 4 | 1 | `single` | Kaelen Voss plays for Thornfield Athletic $\rightarrow$ acquired by Brimstone Sports Holdings $\rightarrow$ Vanguard Crest Capital $\rightarrow$ Board Chair advises policy council | 3 |
| **C0004** | 2 | 0 | 1 | 0 | `single` | Mireille Danton is correspondent for Veridian Wire $\rightarrow$ operates from Caldora Reach (0-update control) | 2 |
| **C0005** | 2 | 1 | 2 | 1 | `multi` | Aethelgard Endowment concurrently funds Pyxis Gridworks (Frostmere), Lumen Spire Solar (Amberwick), and Tidewell Turbines (Kelpstone Quay, divested `2022-04-01`) | 2 |
| **C0006** | 3 | 1 | 3 | 1 | `single` | Cassian Ward works at Lumenox Optics $\rightarrow$ subsidiary of Kestrel Heavy Industries $\rightarrow$ Solaria Precision Group (effective `2021-03-01`, published `2022-09-15`) $\rightarrow$ CEO | 3 |
| **C0007** | 3 | 1 | 3 | 2 | `multi` | Zephyr Atmospheric Center collaborates concurrently with Borealis Lidar Lab (Skylark Ridge, Mayor Thaddeus Holm $\rightarrow$ Linnea Storn) and Cirrus Telemetry Unit (Windward Cove, Mayor Berenice Quayle) | 3 |
| **C0008** | 4 | 3 | 4 | 2 | `single` | **High-Difficulty:** Leander Frost $\rightarrow$ employer $\rightarrow$ parent company $\rightarrow$ HQ municipality $\rightarrow$ Mayor (updates at hops 1, 2, & 4) | 4 |
| **C0009** | 4 | 4 | 4 | 4 | `single` | **High-Difficulty:** Talia Vane-Mercer $\rightarrow$ news agency $\rightarrow$ parent media group $\rightarrow$ Director (double successive replacement) $\rightarrow$ advised body | 5 |
| **C0010** | 5 | 3 | 5 | 2 | `single` | **High-Difficulty 5-Hop:** Seraphina Kade $\rightarrow$ employer $\rightarrow$ parent group $\rightarrow$ HQ municipality $\rightarrow$ Mayor $\rightarrow$ advised resilience council | 4 |
