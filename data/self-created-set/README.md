# Temporal Multi-Hop GraphRAG Base Test (`self-created-set`)

## 1. Purpose and Scope

This dataset (`data/self-created-set/`) is a **hand-authored, fictional 10-case base test and regression suite** designed to make temporal retrieval and supersession failures visible and repeatable before running large-scale evaluations on benchmarks such as MQuAKE.

It is **not** a public benchmark and is **not** intended as a statistically significant evaluation. Instead, it isolates specific temporal multi-hop reasoning patterns—where dated prose documents establish an earlier fact and a later replacement—to test whether a system answers two-hop questions using the facts valid at the requested `as_of` date rather than stale facts that remain in the corpus.

## 2. Strict Separation Rule (GraphRAG Input vs. Evaluation Metadata)

- **Only files under `corpus/` (`corpus/T01/*.txt` through `corpus/T10/*.txt`) may be provided to Microsoft GraphRAG indexing.**
- **Files under `evaluation/` (`evaluation/cases.jsonl` and `evaluation/failure_categories.md`) and this `README.md` must never be indexed by GraphRAG.**
- The questions, `as_of` dates, gold answers, canonical relation names, expected reasoning paths, and failure categories live strictly outside the indexed corpus in `evaluation/cases.jsonl`.
- No file under `corpus/` contains structured triples, relation labels (e.g., `works_at`, `ceo_of`), `valid_from` / `valid_to` fields, or answer-key annotations. Every fact must be extracted from natural dated prose.

## 3. Hypotheses Under Test

Static Microsoft GraphRAG is expected to extract and retain both historical and updated statements in its entity-relationship graph and community summaries without resolving temporal supersession; this is an **empirical observation to test, not an assumed result**.

The intended architectural comparison is:

```text
A. Static Microsoft GraphRAG: all documents indexed, no validity/supersession logic.
B. Temporal GraphRAG extension: dated per-fact records, supersession, as-of filtering, then retrieval.
```

## 4. Logging and Diagnostic Evaluation Protocol

When running evaluations against `evaluation/cases.jsonl`, the evaluation harness must save **both**:

1. The **final generated answer**; and
2. The **retrieved context / `TextUnits` / extracted entities and relationships** supplied to the synthesis prompt.

Recording the retrieved evidence is essential because the primary purpose of this suite is to diagnose *stale-evidence retrieval, bridge gaps, false supersession, and ingestion-order bugs* (see `evaluation/failure_categories.md`), rather than merely computing end-to-end answer accuracy.

## 5. Case Overview (`T01`–`T10`)

Each case uses completely isolated fictional entities (people, companies, municipalities, republics, clubs, and institutions) so neither LLM parametric memory nor cross-case entity contamination can affect results.

| Case | Pattern | Chain Summary | Temporal Cue Style |
|---|---|---|---|
| **T01** | Updated first hop (Locked scenario) | Lina Tan moves from Meridian Analytics (CEO Omar Aziz) to Aurora Systems (CEO Priya Shah) | `"now"` (`T01-current`), `"in 2021"` (`T01-historical`) |
| **T02** | Updated first hop (Headquarters → Mayor) | Vespera BioLabs relocates HQ from Corvalis Bay (Mayor Harlan Vance) to Sunspire Harbor (Mayor Celeste Morimoto) | `"As of 2024"` |
| **T03** | Updated first hop (Club → Head Coach) | Mateo Lindqvist transfers from Ironvale Rovers (Coach Garrett Thorne) to Silvercrest United (Coach Nadia Kouri) | `"currently"` |
| **T04** | Updated first hop + **Late-Ingestion Test** | Dr. Soren Halvorsen moves from Kestrel Institute of Climatology (Director Evelina Drost) to Thalassa Marine Center (Director Kenji Takahashi) | `"As of 2024"` |
| **T05** | Updated second hop (Head of Government) | Astrid Lindholm represents the Republic of Valdris; Prime Minister changes from Henrik Solberg to Freja Nystrom | `"As of 2024"` |
| **T06** | Updated second hop (Conglomerate Chair) | Orinthia Robotics remains a subsidiary of Halcyon Industrial Group; Board Chair changes from Victor Malmstrom to Helena Varga | `"currently"` |
| **T07** | Updated second hop (Artistic Director) | Clara Beaumont remains principal violinist of Aurelia Symphony Orchestra; Artistic Director changes from Lorenzo Bellini to Renata Kovacs | `"As of 2024"` |
| **T08** | Both hops updated | Tariq Al-Mansoor moves from CinderPeak Cloud (CTO Marcus Sterling → Diana Chen) to ZephyrNet Technologies (CTO Gavin O'Connor → Amara Okafor) | `"As of 2024"` |
| **T09** | Historical `as-of` retrieval | Nikolai Volkov is stationed at Port Veridian bureau (Chief Cassandra Morales) in 2019–2021, then reassigned to New Caldora bureau (Chief Desmond Quarles) in 2022 | `"In 2020"` (`T09-historical`), `"As of 2024"` (`T09-current`) |
| **T10** | Multi-valued non-supersession | Solis Sovereign Fund holds concurrent active stakes in Borealis Grid Corp in Frosthaven (CEO Quentin Rousseau) and Verdant Spire Energy in Amberfall (CEO Mei-Ling Zhao) | `"As of 2024"` |

## 6. Special Requirement: Late-Arrival Ingestion Order (`T04`)

Case **T04** is the designated **late-ingestion test** (`late_arrival_order_error`). Although the document publication dates inside the text establish that Dr. Soren Halvorsen worked at the Kestrel Institute of Climatology in 2018–2019 and moved to the Thalassa Marine Center in 2023, the `ingest_order` in `evaluation/cases.jsonl` intentionally feeds the **newer 2023 documents first** and the **older 2018–2019 documents later**:

1. `T04/2023-06-22-director-statement.txt` (Published: 22 June 2023)
2. `T04/2023-02-10-affiliation-change.txt` (Published: 10 February 2023)
3. `T04/2019-05-18-institute-leadership.txt` (Published: 18 May 2019)
4. `T04/2018-09-01-fellowship-appointment.txt` (Published: 1 September 2018)

When validating the temporal fact store, documents **must** be ingested in the exact sequence listed in each case's `ingest_order` array so that systems relying on ingestion order rather than document timestamps fail visibly on `T04`.
