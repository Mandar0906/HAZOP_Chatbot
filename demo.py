"""Phase 4 demo: type a question, get an answer from the HAZOP chatbot.

    py demo.py               grounded chatbot (uses the knowledge graph)
    py demo.py --no-graph    baseline chatbot (no graph)
    py demo.py --compare     shows both answers side by side (good for the presentation)
Type 'quit' to stop.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from chatbot import answer  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else "--graph"
print("HAZOP chatbot for reactor R0301. Type 'quit' to stop.\n")

while True:
    question = input("Question: ").strip()
    if question.lower() in ("quit", "exit", "q"):
        break
    if not question:
        continue

    if mode in ("--graph", "--compare"):
        result = answer(question, use_graph=True)
        print("\n--- WITH knowledge graph ---")
        print("Matched:", ", ".join(result["retrieved_ids"]) or "(nothing)")
        print(result["answer"])

    if mode in ("--no-graph", "--compare"):
        result = answer(question, use_graph=False)
        print("\n--- WITHOUT knowledge graph ---")
        print(result["answer"])
    print()