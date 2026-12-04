# Phase 1: Equipment choice and hazard data

## Equipment
**Reactor R0301**: the carbon disulfide reactor in the "72 kt/a Sulfur Recovery and Carbon
Disulfide Production Project" (the paper's Design Work 1).

Design intention (as given in the paper): liquid sulfur from the storage tank is vaporized and
mixed with methane-rich natural gas, reaching a feed temperature of about 500 °C, and is then fed
into the carbon disulfide reactor.

## Source
Li, Z. & Zhao, J. (2025). HAZOPCT: A HAZOP analysis completeness tool based on knowledge graph
reasoning. *Process Safety and Environmental Protection* 197, 107025. **Table 10** (pp. 16–17).

We use the reference paper's own HAZOP table rather than a textbook example (outline §3,
Phase 1). This keeps the dataset traceable to the paper and lets our graph use the same
deviation → cause / consequence / safeguard structure as the paper's case study.

## What the dataset contains (`hazop_entries.csv`)
| | Count |
|---|---|
| HAZOP rows (one cause each) | 25 |
| Deviations | 7 |
| Unique causes | 13 |
| Unique consequences | 6 |
| Unique safeguards | 10 |
| Unique suggestions | 17 |

Deviations covered: Gas feed flow (More, Less, None), Temperature (More, Less),
Pressure (More, Less).

Many items repeat across deviations. For example, "Feed pump P0301 has malfunctioned" causes four
different deviations, and "Low flow alarm FAL-301" protects against eight rows. These shared items
become shared nodes in the knowledge graph (Phase 2). They are also what the completeness
experiment learns from.

## Cleaning decisions
The paper sometimes words the same item differently in different rows. Each such variant was
merged to one wording so that it becomes one node. Every change is listed in
`normalization_log.csv`. No cause, consequence or safeguard was added or removed.

## Coverage gap vs the outline
The outline lists the parameters Flow, Temperature, Pressure and **Level**, and the guidewords
No, More, Less and **Reverse**. Table 10 has no Level or Reverse rows (the paper uses "None" for
"No"). The options are:
1. Accept the gap and state it under Limitations (recommended: the dataset stays 100% from
   the paper).
2. Add 3–5 Level or Reverse rows from a cited textbook HAZOP, with the `source` column saying so.

## Re-checking the data
`python src/check_data.py` validates the file against `CONTRACT.md` and prints the summary above.
