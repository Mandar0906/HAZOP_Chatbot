"""Phase 3 test. Run from the project folder:  py tests/test_retrieve.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from retrieve import format_context, retrieve

D = "DEV:reactor_r0301|"
FLOW_LESS, FLOW_NONE, FLOW_MORE = D + "gas_feed_flow|less", D + "gas_feed_flow|none", D + "gas_feed_flow|more"
TEMP_LESS, TEMP_MORE = D + "temperature|less", D + "temperature|more"
PRES_LESS, PRES_MORE = D + "pressure|less", D + "pressure|more"

# (question, acceptable answers). A pump failure causes 4 deviations in Table 10, so all 4 are accepted.
IN_GRAPH = [
    ("What happens if the feed pump stops working?", {FLOW_LESS, FLOW_NONE, TEMP_LESS, PRES_LESS}),
    ("What causes the reactor to overheat?", {TEMP_MORE}),
    ("Why would the pressure in the reactor drop?", {PRES_LESS}),
    ("What if no gas feed reaches the reactor at all?", {FLOW_NONE}),
    ("What protects against too much feed flow?", {FLOW_MORE}),
    ("What happens if the downstream pipeline gets blocked?", {PRES_MORE}),
    ("What if heat exchanger E0302 fails?", {TEMP_LESS}),
    ("What are the safeguards when the reactor temperature is too low?", {TEMP_LESS}),
    ("What happens if the reactor itself leaks?", {PRES_LESS}),
    ("Valve FV-301 is stuck wide open - what happens?", {FLOW_MORE, TEMP_MORE, PRES_MORE}),
    ("What happens if the pressure gets too high?", {PRES_MORE}),
]
OUT_OF_GRAPH = ["What happens if the agitator motor fails?", "What is the boiling point of water?"]


def main():
    top1 = top3 = 0
    print("In-graph questions (want a correct deviation in the top 3):")
    for q, ok in IN_GRAPH:
        ids = [r["deviation_id"] for r in retrieve(q)]
        hit1, hit3 = bool(ids) and ids[0] in ok, any(i in ok for i in ids[:3])
        top1 += hit1
        top3 += hit3
        got = ", ".join(i.replace(D, "") for i in ids) or "(nothing)"
        print(f"  [{'PASS' if hit3 else 'FAIL'}] {q}\n         got: {got}")

    print("\nOut-of-graph questions (want nothing returned):")
    oog = 0
    for q in OUT_OF_GRAPH:
        res = retrieve(q)
        oog += not res
        got = ", ".join(r["deviation_id"].replace(D, "") for r in res) or "(nothing)"
        print(f"  [{'PASS' if not res else 'FAIL'}] {q}\n         got: {got}")

    ctx_ok = format_context([]) == "" and "Causes" in format_context(retrieve(IN_GRAPH[0][0]))
    n = len(IN_GRAPH)
    print(f"\nTop-1: {top1}/{n}   Top-3: {top3}/{n}   Out-of-graph: {oog}/2   "
          f"format_context: {'OK' if ctx_ok else 'NOT OK'}")
    print("PHASE 3 DONE" if top3 >= n - 2 and oog == 2 and ctx_ok else "Not there yet")


if __name__ == "__main__":
    main()