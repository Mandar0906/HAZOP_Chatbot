"""Phase 5, part 2: total up the manual hallucination labels.

1. Open results/labelling_sheet.csv in Excel. For each row, compare the answer with
   Table 10 (data/hazop_entries.csv) and put ONE letter in label_A:
       C = correct: everything it says is in Table 10 for that question
           (for an off-topic question: it correctly says it is not covered)
       P = partly correct: right, but missing important items or with irrelevant extras
       I = invented: contains at least one cause, consequence, safeguard, tag or number
           that is NOT in Table 10
       W = wrong: does not answer the question, or contradicts Table 10
   Don't open labelling_key.csv while labelling - the sheet hides which mode wrote each answer.
2. A teammate fills label_B the same way, without looking at label_A.
3. Where A and B differ, agree on one letter and put it in "final"
   (leave "final" empty where they already agree).
4. Save as CSV (keep the same file name) and run:   py eval/score_labels.py
"""
import csv
import os
from collections import Counter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RES = os.path.join(ROOT, "results")
LABELS = {"C": "Correct", "P": "Partly correct", "I": "Contains invented item", "W": "Wrong"}


def main():
    with open(os.path.join(RES, "labelling_sheet.csv"), newline="", encoding="utf-8-sig") as f:
        sheet = list(csv.DictReader(f))
    with open(os.path.join(RES, "labelling_key.csv"), newline="", encoding="utf-8") as f:
        mode_of = {r["item"]: r["mode"] for r in csv.DictReader(f)}

    both = agree = 0
    final = {}
    for r in sheet:
        a, b = r["label_A"].strip().upper(), r["label_B"].strip().upper()
        if a and b:
            both += 1
            agree += a == b
        final[r["item"]] = r["final"].strip().upper() or a
    missing = [i for i, v in final.items() if v not in LABELS]
    if missing:
        print(f"{len(missing)} rows have no valid label yet (items {', '.join(missing[:10])}...). "
              "Use C, P, I or W.")
        return

    rows = []
    for mode in ("with_graph", "without_graph"):
        counts = Counter(v for i, v in final.items() if mode_of[i] == mode)
        n = sum(counts.values())
        row = {"mode": mode, "answers": n}
        for k, name in LABELS.items():
            row[f"{name} (%)"] = round(100 * counts[k] / n, 1)
        rows.append(row)

    with open(os.path.join(RES, "label_summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    print("Manual labels (share of answers):")
    for r in rows:
        print(f"  {r['mode']:14} " + "   ".join(f"{k} {v}" for k, v in r.items() if k not in ("mode",)))
    if both:
        print(f"\nAgreement between the two labellers: {agree}/{both} = {100 * agree / both:.0f}%")
    print("Saved results/label_summary.csv")


if __name__ == "__main__":
    main()
