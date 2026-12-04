# HAZOP Knowledge-Graph Chatbot (GraphRAG for Process Safety)

A chatbot that answers *"what happens if something goes wrong?"* questions about a chemical reactor by **retrieving facts from a HAZOP knowledge graph** instead of guessing, and **refuses** when the answer isn't in the graph.

Built on the HAZOP study for reactor **R0301** (the CS₂ reactor in a sulfur-recovery plant) from:

> Li, Z. & Zhao, J. (2025). *HAZOPCT: A HAZOP analysis completeness tool based on knowledge graph reasoning.* Process Safety and Environmental Protection, 197, 107025.

## Result

Same LLM (`gpt-oss-120b` on Groq, temperature 0), same 25 held-out questions, with vs. without the graph:

| Measure | With graph | Without graph |
|---|---|---|
| Fully correct answers | **80%** | 4% |
| Answers containing invented items | **0%** | 88% |
| Key facts mentioned (20 answerable Qs) | **85%** | 19% |
| Out-of-scope questions correctly declined | **100%** | 20% |
| Answerable questions wrongly declined | 10% | 0% |
| Retrieval: right deviation top-1 / top-3 | 75% / 90% | – |

Grounding cut hallucinated content from 88% of answers to 0%. Every remaining failure was a *safe* refusal, not a wrong answer.

![Evaluation](figures/fig_eval_comparison.png)

## Pipeline

```
HAZOP table (25 rows)  →  validated CSV  →  knowledge graph (NetworkX, 75 nodes / 114 edges)
        →  keyword retrieval (top-3 deviations)  →  grounded LLM answer  or  "not covered"
        →  evaluation vs. no-graph baseline
```

1. **Data** – `data/hazop_entries.csv`: Table 10 of the paper, normalised (every wording merge logged in `normalization_log.csv`), validated by `src/check_data.py`.
2. **Knowledge graph** – `src/build_graph.py`: `Deviation –caused_by→ Cause`, `–results_in→ Consequence`, `–prevented_by→ Safeguard`, `–recommends→ Suggestion`, plus equipment/instrument tag links. Every edge stores the source row IDs, so each fact is traceable. Five integrity checks, including a full CSV↔graph round trip. Exported as JSON, GraphML and triplets.
3. **Retrieval** – `src/retrieve.py`: tokenisation, stopwords, a domain synonym map ("overheats" → high temperature, "fails" → malfunctioned), keyword-overlap scoring with a `MIN_SCORE = 2` threshold and `k = 3`.
4. **Chatbot** – `src/chatbot.py` + `src/llm.py`: if retrieval finds nothing, the LLM is never called and the bot returns *"This is not covered in the hazard knowledge graph."* Otherwise the facts go into a strict "answer ONLY from this" prompt. A baseline mode uses the same model and reactor description with no graph.
5. **Evaluation** – `eval/run_eval.py`: 50 calls (25 questions × 2 modes) with retry/resume, automatic metrics (retrieval hit rate, key-fact coverage, refusal rate, invented-tag detection), plus a blind, shuffled manual-labelling sheet scored by `eval/score_labels.py`.

![Knowledge graph](figures/fig_graph_overview.png)

## Run it

```bash
pip install -r requirements.txt

python src/check_data.py            # validate the dataset
python src/build_graph.py           # build + check the graph
python src/draw_graph.py            # figures
python tests/test_retrieve.py       # retrieval dev test
python tests/test_chatbot_offline.py   # wiring test with a fake LLM (no API key needed)

export GROQ_API_KEY="gsk_..."       # Windows PowerShell: $env:GROQ_API_KEY="gsk_..."
python demo.py --compare            # interactive, with vs. without graph side by side
python eval/run_eval.py             # reuses saved answers; --fresh to re-query, --dry-run for no API calls
python eval/score_labels.py
```

Try `"What happens if the agitator motor fails?"` in compare mode: the grounded bot declines (there is no agitator in the HAZOP); the baseline confidently invents one.

## Repository layout

```
data/      HAZOP CSV, graph (json/graphml/triplets), test questions, phase notes
src/       check_data, build_graph, draw_graph, retrieve, llm, chatbot
tests/     retrieval test, offline chatbot test
eval/      run_eval, score_labels
results/   answers, metrics, labelling sheets
figures/   graph and evaluation plots
demo.py    interactive demo
CONTRACT.md  team interface spec (file formats, function signatures)
```

## Limitations and next steps

- One reactor, 25 rows (the paper has 19 plants, 9,742 triplets).
- Keyword search misses paraphrases; safeguards and suggestions aren't searchable (caused both wrong refusals). Next: embedding / hybrid retrieval.
- Retrieval returns whole deviations, so answers sometimes include safeguards of a sibling cause. Next: row-level retrieval using the row IDs already stored on edges.
- Single labeller. Next: second annotator + agreement score.
- No learned link prediction (TransE / KBGAT / ConvKB as in the paper) to suggest missing HAZOP entries.

This adapts the paper's graph representation and case study; it is **not** a replication of its link-prediction models.
