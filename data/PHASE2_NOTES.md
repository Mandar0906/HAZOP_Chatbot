# Phase 2: Building the knowledge graph

## What was built
`src/build_graph.py` reads `data/hazop_entries.csv` (Phase 1) and builds a directed graph with
NetworkX. It saves the graph in three formats:

| File | What it is | Who uses it |
|---|---|---|
| `data/hazop_graph.json` | The graph itself (NetworkX node-link format) | Phase 3 retrieval, Phase 4 chatbot |
| `data/hazop_graph.graphml` | The same graph in a standard format | Opening in Gephi / yEd for figures |
| `data/hazop_graph_triplets.csv` | Every edge as (head, relation, tail), the paper's representation | Completeness experiment, report appendix |

Rebuild at any time with `python src/build_graph.py`.

## Graph structure
It follows the reference paper (Li & Zhao 2025, Sec. 2.3.4): every HAZOP result is attached
directly to its deviation through the paper's three relations.

```
Equipment --has_parameter--> Parameter --has_deviation--> Deviation --has_guideword--> Guideword
Deviation --caused_by-->    Cause
Deviation --results_in-->   Consequence
Deviation --prevented_by--> Safeguard
Deviation --recommends-->   Suggestion
Cause / Safeguard --related_to--> Equipment or instrument tag (P0301, FV-301, FAL-301, ...)
```

The last line mirrors the paper's entity linking (Sec. 2.2.2), where tags found in the
cause/safeguard text are linked to equipment nodes. Here a regular expression does that job.

Every edge stores the Phase 1 row IDs it came from (`rows`), so any fact in the graph can be
traced back to its line in Table 10.

## Size
| | Count |
|---|---|
| Nodes | 75 |
| Edges (triplets) | 114 |
| HAZOP-result triplets (caused_by + results_in + prevented_by) | 52 |
| Node types | 7 deviations, 13 causes, 6 consequences, 10 safeguards, 17 suggestions, 3 parameters, 3 guidewords, 6 equipment, 10 instruments |

For comparison, the paper's graph has 3,743 entities and 9,742 triplets across 19 plant designs.
Ours covers one reactor, which is what keeps it small enough to build and check by hand.

## Checks the script runs
1. Every node has a type and a label, and its ID prefix matches its type.
2. Every edge records which CSV row(s) it came from.
3. Every deviation has at least one cause, one consequence and one safeguard.
4. **Round trip:** for each of the 25 CSV rows, the cause, consequences, safeguards and
   suggestions read back from the graph match the CSV exactly, so nothing was lost or invented.
5. The graph is one connected piece.

All pass. The script also reproduces the team's agreed seed graph (`seed_graph.json`) exactly,
so Phases 3–5, which were developed against the seed, work on the real graph unchanged.

## What the graph shows that the table hides
Several items are shared across deviations. For example, *Feed pump P0301 has malfunctioned*
causes four deviations (low/no flow, low temperature, low pressure), and the low flow alarm
FAL-301 protects against every flow deviation. In the flat table these links are scattered
across rows; in the graph each is one node with several edges.

## Figures (`figures/`)
- `fig_graph_overview.png`: all 7 deviations with their causes, consequences and safeguards
  (suggestions and tags left out for readability).
- `fig_graph_neighbourhood.png`: one deviation (low gas feed flow) with everything attached to
  it, including suggestions and the equipment/instrument tags. Redraw it for another deviation
  with `python src/draw_graph.py --dev "DEV:reactor_r0301|pressure|more"`.
