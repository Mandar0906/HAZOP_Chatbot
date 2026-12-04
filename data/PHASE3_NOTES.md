# Phase 3: Search (retrieval) step

## What it does

`src/retrieve.py` takes a plain-English question, finds the best-matching deviation(s) in the
knowledge graph, and returns their causes, consequences, safeguards and suggestions. If nothing
matches well enough, it returns nothing, so the chatbot can say "not covered" instead of
guessing. `format_context()` turns the result into a short text block for the chatbot prompt
(Phase 4).

## Method: keyword overlap

1. **Clean the question into keywords.** Lowercase it, remove filler words ("what", "the",
   "if", ...) and add synonyms that translate everyday words into the graph's wording,
   e.g. _fails → malfunctioned_, _leaks → leakage_, _overheat → high temperature_. This is a
   plain-English version of the synonym table used in the reference paper (Table 7).
2. **Describe each deviation in words.** Each of the 7 deviations is described by its own label,
   its parameter, its guideword and all its causes. The causes are included because people
   usually ask about a cause ("what if the pump fails?") rather than naming the deviation.
3. **Score.** Each deviation's score is the number of keywords it shares with the question.
4. **Filter and rank.** Deviations scoring below `MIN_SCORE` are dropped; the rest are sorted
   best first and the top 3 are returned.

## Settings and why

- **`MIN_SCORE = 2`.** With a threshold of 1, the off-topic question "What happens if the
  agitator motor fails?" matched all 7 deviations through the single word "malfunctioned"
  (from "fails"). Requiring two shared keywords rejects it, while real questions still pass.
- **Top k = 3.** Several deviations often share a cause (see Example 1), so returning more
  than one is useful.
- **Synonyms used:** overheat/overheating/hot → high temperature; cold → low temperature;
  fails/fail/breaks/trips/stuck → malfunctioned; stops → malfunctioned, no;
  leaks/leak → leakage; blocked → blockage; drop/drops → low.

## Results (tests/test_retrieve.py)

| Check                                                     | Result      |
| --------------------------------------------------------- | ----------- |
| In-graph questions with a correct deviation in the top 3  | **10 / 11** |
| In-graph questions with a correct deviation ranked first  | 10 / 11     |
| Off-topic questions correctly rejected (nothing returned) | **2 / 2**   |

## Examples

**1. "What happens if the feed pump fails?"** Keywords: _feed, pump, fails, malfunctioned_.
Four deviations score 3 (_feed, pump, malfunctioned_): low feed flow, no feed flow, low
temperature and low pressure. This is correct, because in Table 10 the same pump failure
causes all four. The top 3 are returned with their safeguards, e.g. backup pump P0301B and
low flow alarm FAL-301.

**2. "What happens if the agitator motor fails?"** Keywords: _agitator, motor, fails,
malfunctioned_. Every deviation shares only one word ("malfunctioned"), so all score 1, below
the threshold. Nothing is returned, which is correct: the graph has no agitator.

## Limitations

- **"What happens if the reactor itself leaks?" fails.** The matching cause is "Leakage from
  the reactor R0301" (low pressure), but "reactor" appears in every deviation's description, so
  it does not help tell them apart. "Leakage" also appears under three other deviations (leakage
  from upstream equipment V0301/V0302). Four deviations tie at score 2, and the correct one
  falls just outside the top 3.
- **Ties are not broken by meaning.** In Example 1 all four deviations are equally valid, but
  only three fit in the top 3, so low pressure is cut off.
- **Keyword matching does not understand meaning.** It only knows the words in its synonym
  list; a question like "the feed motor died" would need "died" added by hand. Matching by
  meaning (sentence embeddings, similar to the paper's BERT embeddings) is a possible
  improvement.
