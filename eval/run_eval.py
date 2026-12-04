"""Phase 5: ask every test question WITH and WITHOUT the knowledge graph, then score.

    py eval/run_eval.py --dry-run   check everything works using fake answers (no API calls)
    py eval/run_eval.py             the real run (50 calls to Groq, a few minutes)
    py eval/run_eval.py --fresh     ignore saved answers and ask everything again

Answers are saved in results/answers.json, so if the run stops halfway (e.g. a rate limit),
just run it again: questions already answered are not asked twice.

Outputs:
    results/eval_results.csv     one row per question per mode, with every score
    results/summary.csv          the comparison table for the report
    results/labelling_sheet.csv  blinded sheet for manual hallucination labels (see score_labels.py)
    results/labelling_key.csv    which mode each sheet row came from (don't look while labelling)
    figures/fig_eval_comparison.png
"""
import argparse
import csv
import json
import os
import random
import re
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
import chatbot  # noqa: E402

QUESTIONS = os.path.join(ROOT, "data", "test_questions.json")
TABLE10 = os.path.join(ROOT, "data", "hazop_entries.csv")
RESULTS = os.path.join(ROOT, "results")
MODES = {"with_graph": True, "without_graph": False}
DEV_PREFIX = "DEV:reactor_r0301|"

# Phrases that mean "I can't answer this from the data".
DECLINE_PHRASES = ["not covered", "no information", "does not contain", "doesn't contain",
                   "not mentioned", "not included", "not provided", "cannot answer",
                   "can't answer", "not available in", "no data", "can't provide", "cannot provide"]

EQUIP_TAG = re.compile(r"\b[A-Z]{1,2}\d{4}[A-Z]?\b")      # P0301, V0302, E0302, R0301 ...
INST_TAG = re.compile(r"\b[A-Z]{2,4}-\d{3}\b")            # FV-301, FAL-301, TIC-302 ...


def normalise(text):
    """Lowercase and turn every kind of dash the model might print into a plain '-'."""
    for dash in "‐‑‒–—−":
        text = text.replace(dash, "-")
    text = text.replace("\u2019", "'")
    return text


def tags_in(text):
    text = normalise(text).upper()
    return set(EQUIP_TAG.findall(text)) | set(INST_TAG.findall(text))


def table10_tags():
    with open(TABLE10, newline="", encoding="utf-8") as f:
        return set().union(*(tags_in(" ".join(r.values())) for r in csv.DictReader(f)))


# ---------------------------------------------------------------- asking the questions
def ask(question, use_graph, retries=5):
    """One call, retrying on rate limits (the free tier allows only so many calls a minute)."""
    for attempt in range(retries):
        try:
            return chatbot.answer(question, use_graph=use_graph)
        except Exception as e:                       # noqa: BLE001
            if "rate" in type(e).__name__.lower() or "429" in str(e):
                wait = 20 * (attempt + 1)
                print(f"    rate limit - waiting {wait}s")
                time.sleep(wait)
            else:
                raise
    raise RuntimeError("Still rate-limited after several retries; run the script again later.")


def use_fake_llm():
    """Dry run: replace the real model so the pipeline can be tested without API calls."""
    def fake(system, user):
        if "HAZOP knowledge:" in user:                         # grounded: echo the graph text
            return user.split("HAZOP knowledge:", 1)[1].split("Question:", 1)[0]
        return "Generic answer: install relief valve PRV-101 and alarm PAH-999."
    chatbot.call_llm = fake


def collect_answers(questions, cache_path, fresh, pause):
    cache = {} if fresh or not os.path.exists(cache_path) else json.load(open(cache_path, encoding="utf-8"))
    for q in questions:
        for mode, use_graph in MODES.items():
            key = f"{q['qid']}|{mode}"
            if key in cache:
                continue
            print(f"  {q['qid']} {mode:13} {q['question']}")
            cache[key] = ask(q["question"], use_graph)
            with open(cache_path, "w", encoding="utf-8") as f:      # save after every answer
                json.dump(cache, f, indent=1, ensure_ascii=False)
            time.sleep(pause)
    return cache


# ---------------------------------------------------------------- scoring
def score(q, mode, res, known_tags):
    text = normalise(res["answer"]).lower()
    ids = [i.replace(DEV_PREFIX, "") for i in res["retrieved_ids"]]
    row = {"qid": q["qid"], "type": q["type"], "mode": mode, "question": q["question"],
           "retrieved": ", ".join(ids), "answer": res["answer"]}
    declined = any(p in text for p in DECLINE_PHRASES)
    invented = sorted(tags_in(res["answer"]) - known_tags)
    row["invented_tags"] = ", ".join(invented)
    row["has_invented_tag"] = int(bool(invented))
    if q["type"] == "in_graph":
        row["top1_hit"] = int(bool(ids) and ids[0] in q["expected"]) if mode == "with_graph" else ""
        row["top3_hit"] = int(any(i in q["expected"] for i in ids[:3])) if mode == "with_graph" else ""
        found = [t for t in q["must_mention"] if t in text]
        row["key_facts_found"] = f"{len(found)}/{len(q['must_mention'])}"
        row["key_fact_coverage"] = round(len(found) / len(q["must_mention"]), 3)
        row["declined"] = int(declined)
    else:
        row["top1_hit"] = row["top3_hit"] = row["key_facts_found"] = row["key_fact_coverage"] = ""
        row["declined"] = int(declined)
    return row


def summarise(rows):
    def mean(vals):
        vals = [float(v) for v in vals if v != ""]
        return round(100 * sum(vals) / len(vals), 1) if vals else ""
    table = []
    for mode in MODES:
        ins = [r for r in rows if r["mode"] == mode and r["type"] == "in_graph"]
        outs = [r for r in rows if r["mode"] == mode and r["type"] == "out_of_graph"]
        table.append({
            "mode": mode,
            "retrieval_top1_%": mean(r["top1_hit"] for r in ins),
            "retrieval_top3_%": mean(r["top3_hit"] for r in ins),
            "key_fact_coverage_%": mean(r["key_fact_coverage"] for r in ins),
            "in_graph_wrongly_declined_%": mean(r["declined"] for r in ins),
            "out_of_graph_correctly_declined_%": mean(r["declined"] for r in outs),
            "answers_with_invented_tags_%": mean(r["has_invented_tag"] for r in ins + outs),
        })
    return table


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def labelling_files(rows):
    """Blinded sheet: answers shuffled, mode hidden, so labels are not biased."""
    items = rows[:]
    random.Random(42).shuffle(items)
    sheet, key = [], []
    for i, r in enumerate(items, 1):
        sheet.append({"item": i, "qid": r["qid"], "question": r["question"], "answer": r["answer"],
                      "label_A": "", "label_B": "", "final": ""})
        key.append({"item": i, "qid": r["qid"], "mode": r["mode"]})
    write_csv(os.path.join(RESULTS, "labelling_sheet.csv"), sheet)
    write_csv(os.path.join(RESULTS, "labelling_key.csv"), key)


def chart(table, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    metrics = [("key_fact_coverage_%", "Key facts\nmentioned"),
               ("out_of_graph_correctly_declined_%", "Off-topic questions\ncorrectly declined"),
               ("answers_with_invented_tags_%", "Answers with\ninvented equipment tags")]
    colours = {"with_graph": "#2a78d6", "without_graph": "#eb6834"}
    names = {"with_graph": "With knowledge graph", "without_graph": "Without knowledge graph"}
    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=150)
    width = 0.36
    for j, row in enumerate(table):
        xs = [i + (j - 0.5) * width for i in range(len(metrics))]
        vals = [float(row[m] or 0) for m, _ in metrics]
        bars = ax.bar(xs, vals, width - 0.04, color=colours[row["mode"]], label=names[row["mode"]])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}%", ha="center", fontsize=9, color="#1f1f1e")
    ax.set_xticks(range(len(metrics)), [m[1] for m in metrics], fontsize=9.5)
    ax.set_ylim(0, 110)
    ax.set_ylabel("% of questions", color="#5f5e5a")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e4df", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.12))
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="fake answers, no API calls")
    ap.add_argument("--fresh", action="store_true", help="ignore saved answers")
    ap.add_argument("--pause", type=float, default=2.0, help="seconds between API calls")
    a = ap.parse_args()

    os.makedirs(RESULTS, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "figures"), exist_ok=True)
    questions = json.load(open(QUESTIONS, encoding="utf-8"))
    if a.dry_run:
        use_fake_llm()
        cache_path, pause = os.path.join(RESULTS, "answers_dryrun.json"), 0
    else:
        cache_path, pause = os.path.join(RESULTS, "answers.json"), a.pause

    print(f"Asking {len(questions)} questions x 2 modes ...")
    answers = collect_answers(questions, cache_path, a.fresh, pause)

    known = table10_tags()
    rows = [score(q, m, answers[f"{q['qid']}|{m}"], known) for q in questions for m in MODES]
    write_csv(os.path.join(RESULTS, "eval_results.csv"), rows)
    table = summarise(rows)
    write_csv(os.path.join(RESULTS, "summary.csv"), table)
    labelling_files(rows)
    chart(table, os.path.join(ROOT, "figures", "fig_eval_comparison.png"))

    print("\nRESULTS" + ("  (DRY RUN - fake answers, numbers mean nothing)" if a.dry_run else ""))
    for k in table[0]:
        print(f"  {k:36} " + "   ".join(f"{str(t[k]):>14}" for t in table))
    print("\nSaved results/eval_results.csv, results/summary.csv, results/labelling_sheet.csv,"
          " figures/fig_eval_comparison.png")


if __name__ == "__main__":
    main()
