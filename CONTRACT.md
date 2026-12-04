# CHE657 HAZOP Knowledge-Graph Assistant — Shared Contract (v2)

Reference paper: Li, Z. & Zhao, J. (2025). HAZOPCT: A HAZOP analysis completeness tool
based on knowledge graph reasoning. *Process Safety and Environmental Protection* 197, 107025.

**Shared source of truth: Table 10 of the paper** (the HAZOP table for reactor R0301:
gas feed flow, temperature and pressure, with More / Less / None; about 25 rows).
Everyone has the paper, so every part can read the data directly without waiting on
anyone else.

Agree on this file on day 1. Change it only if all three of you agree.

## 1. Folder layout

```
hazop-kg/
  data/
    hazop_entries.csv        Part A  (full Table 10, ~25 rows)
    hazop_graph.json         Part A  (built from the CSV)
    test_questions.json      Part C  (written directly from Table 10)
    seed_*                   starter kit (6 rows, for development only)
  src/
    build_graph.py           Part A
    completeness.py          Part A  (link-prediction experiment)
    retrieve.py              Part B
    chatbot.py               Part B
    llm.py                   Part B  (single shared LLM call; A copies it if needed early)
  demo.py                    Part B
  eval/run_eval.py           Part C
  results/                   A writes completeness_*.csv, C writes qa_*.csv
  report/                    C assembles; everyone contributes a section
```

B and C use `data/seed_graph.json` until A delivers `data/hazop_graph.json`.
Switching over is a one-line path change.

## 2. CSV format (`hazop_entries.csv`)

One row = one cause line of Table 10.

| column      | example | notes |
|-------------|---------|-------|
| row_id      | R01 | unique |
| equipment   | Reactor R0301 | identical in every row |
| parameter   | Gas Feed Flow / Temperature / Pressure | identical spelling every time |
| guideword   | More / Less / None | the paper uses "None" for the outline's "No" |
| deviation   | Low gas feed flow to reactor R0301 | same text for every row of that deviation |
| cause       | Feed pump P0301 has malfunctioned | one per row |
| consequence | Reaction slows causing economic loss and inconsistent product quality | several allowed, separated by ` ; ` |
| safeguard   | Backup pump P0301B ; Low flow alarm FAL-301 | each bullet in Table 10 = one item |
| suggestion  | Automate switchover to backup pump P0301B ... | |
| source      | Li & Zhao 2025 Table 10 | |

**Write a repeated item with identical text each time** (e.g. "Low flow alarm FAL-301",
"Feed pump P0301 has malfunctioned"). Shared items become one shared node, and those
shared nodes are what the completeness experiment learns from.

## 3. Graph format (`hazop_graph.json`)

Same triplet structure as the paper (Section 2.3.4): every HAZOP result hangs directly
off its deviation.

NetworkX `DiGraph`. Save: `json.dump(nx.node_link_data(G, edges="links"), f)`.
Load: `nx.node_link_graph(json.load(f), edges="links")`.

Every node has `type` and `label` (human-readable text).
Node ID = prefix + slug (`slug` = lowercase, every run of non-alphanumerics → `_`):

| type        | ID pattern |
|-------------|------------|
| equipment   | `EQ:{equipment}` |
| parameter   | `PAR:{equipment}|{parameter}` |
| guideword   | `GW:{guideword}` |
| deviation   | `DEV:{equipment}|{parameter}|{guideword}` e.g. `DEV:reactor_r0301|gas_feed_flow|less` |
| cause       | `CAU:{cause}` |
| consequence | `CON:{consequence}` |
| safeguard   | `SAF:{safeguard}` |
| suggestion  | `SUG:{suggestion}` |

Every edge has `relation` and `rows` (list of the CSV row_ids it came from):

```
EQ  -has_parameter-> PAR
PAR -has_deviation-> DEV
DEV -has_guideword-> GW
DEV -caused_by->     CAU     ┐
DEV -results_in->    CON     ├ the three "HAZOP result" relations the paper predicts
DEV -prevented_by->  SAF     ┘
DEV -recommends->    SUG
```

Optional (Part A, mirrors the paper's entity linking in Sec. 2.2.2): add an `EQ:` or
`INST:` node for each equipment or instrument tag mentioned in a cause
(P0301, FV-301, V0301, E0302, ...) with `CAU -related_to-> EQ`.

## 4. Test question format (`test_questions.json`)

```json
{"qid": "Q01",
 "question": "What happens if the feed pump on reactor R0301 breaks down?",
 "type": "in_graph",                                   // or "out_of_graph"
 "expected_deviation_ids": ["DEV:reactor_r0301|gas_feed_flow|less",
                            "DEV:reactor_r0301|temperature|less"],
 "must_mention": ["reaction slows", "backup pump", "alarm"]}
```

Deviation IDs follow from the naming rule above, so C can write them straight from
Table 10 without A's files. `must_mention` = short lowercase terms from Table 10 that a
correct answer must contain. Out-of-graph questions have empty lists; the correct
grounded behaviour is to say the knowledge graph does not cover it.

## 5. Python interfaces (B provides, C consumes)

```python
# src/retrieve.py
def retrieve(question: str, graph_path: str = "data/hazop_graph.json",
             k: int = 3, method: str = "keyword") -> list[dict]:
    """method: "keyword" or "embedding". Best match first. Each dict:
    {"deviation_id": "DEV:...", "deviation": str, "parameter": str, "guideword": str,
     "causes": [str], "consequences": [str], "safeguards": [str], "suggestions": [str],
     "score": float}
    Returns [] when nothing scores above the threshold."""

def format_context(results: list[dict]) -> str: ...

# src/chatbot.py
def answer(question: str, use_graph: bool = True, method: str = "keyword") -> dict:
    """{"answer": str, "context": str, "retrieved_ids": [str]}
    use_graph=False -> same model and settings with no context (the ungrounded baseline);
    context "" and retrieved_ids [] in that case."""

# src/llm.py
def call_llm(system: str, user: str) -> str:
    """The only function that talks to the LLM API. Model and settings below."""
```

## 6. LLM settings (shared — fill in on day 1)

- Provider / model: ______________________
- temperature = 0
- API key read from the environment variable `LLM_API_KEY` (never committed)
