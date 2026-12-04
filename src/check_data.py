"""Phase 1 check: validates data/hazop_entries.csv against CONTRACT.md and prints a summary.

Usage:  python src/check_data.py [path/to/hazop_entries.csv]
Exits with code 1 if any rule is broken.
"""
import csv
import sys
from collections import Counter, defaultdict

COLUMNS = ["row_id", "equipment", "parameter", "guideword", "deviation",
           "cause", "consequence", "safeguard", "suggestion", "source"]
PARAMETERS = {"Gas Feed Flow", "Feed Flow", "Coolant Flow", "Temperature", "Pressure", "Level"}
GUIDEWORDS = {"More", "Less", "None", "Reverse"}
SEP = " ; "


def items(cell):
    result = []
    for x in cell.split(";"):      # Step 1: cut at each ;
        cleaned = x.strip()        # Step 2: trim spaces
        if cleaned:                # Step 3: skip empty pieces
            result.append(cleaned)
    return result                  # Step 4: the clean list
# x.strip() trims the spaces from both ends of each piece
# cell.split(";") cuts the text at every ;

def main(path):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        rows = list(reader)

    errors = []
    if header != COLUMNS:
        errors.append(f"header is {header}, expected {COLUMNS}")

    # check for duplicate row IDs
    ids = Counter(r["row_id"] for r in rows)
    errors += [f"duplicate row_id {i}" for i, n in ids.items() if n > 1]

    # check for empty cells, unknown parameters/guidewords, and other formatting issues
    dev_text = defaultdict(set)
    for r in rows:
        rid = r["row_id"]
        for col in COLUMNS:
            if not (r.get(col) or "").strip():
                errors.append(f"{rid}: empty {col}")
        if r["parameter"] not in PARAMETERS:
            errors.append(f"{rid}: unknown parameter '{r['parameter']}'")
        if r["guideword"] not in GUIDEWORDS:
            errors.append(f"{rid}: unknown guideword '{r['guideword']}'")
        for col in ("consequence", "safeguard", "suggestion"):
            if ";" in r[col] and SEP not in r[col]:
                errors.append(f"{rid}: {col} uses ';' without spaces (use ' ; ')")
        if "−" in "".join(r.values()):
            errors.append(f"{rid}: contains a unicode minus; use '-'")
        dev_text[(r["equipment"], r["parameter"], r["guideword"])].add(r["deviation"])

# dev_text[(r["equipment"], r["parameter"], r["guideword"])].add(r["deviation"])
# check that each deviation is worded consistently
    for key, texts in dev_text.items():
        if len(texts) > 1:
            errors.append(f"deviation {key} written {len(texts)} different ways: {sorted(texts)}")

    # summary
    count = lambda col: Counter(x for r in rows for x in items(r[col]))
    causes, cons, safs = Counter(r["cause"] for r in rows), count("consequence"), count("safeguard")
    print(f"File: {path}")
    print(f"Rows: {len(rows)}   Equipment: {sorted({r['equipment'] for r in rows})}")
    print(f"Deviations: {len(dev_text)}")
    for (eq, p, g), _ in sorted(dev_text.items()):
        n = sum(1 for r in rows if (r['parameter'], r['guideword']) == (p, g))
        print(f"   {p:<14} {g:<5} {n} cause rows")
    print(f"Unique causes: {len(causes)}   consequences: {len(cons)}   safeguards: {len(safs)}"
          f"   suggestions: {len({r['suggestion'] for r in rows})}")
    print("Shared items (appear in more than one row):")
    for name, c in (("cause", causes), ("consequence", cons), ("safeguard", safs)):
        for text, n in c.most_common():
            if n > 1:
                print(f"   {name:<11} x{n}  {text}")

    if errors:
        print(f"\n{len(errors)} PROBLEM(S):")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("\nAll checks passed.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/hazop_entries.csv")
