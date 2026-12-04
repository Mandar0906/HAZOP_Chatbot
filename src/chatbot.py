"""Phase 4: the chatbot.

answer(question, use_graph=True)  -> grounded: searches the knowledge graph first,
                                     then answers ONLY from what it found.
answer(question, use_graph=False) -> baseline: same model, same reactor description,
                                     but no graph. Phase 5 compares the two.
"""
from llm import call_llm
from retrieve import format_context, retrieve

NOT_COVERED = "This is not covered in the hazard knowledge graph."

# Both modes get the same short description of the equipment (from the paper's
# Table 10), so the ONLY difference between them is the knowledge graph.
REACTOR = (
    "Reactor R0301 is the carbon disulfide reactor in a 72 kt/a sulfur recovery and "
    "carbon disulfide production plant. Liquid sulfur is vaporized and mixed with "
    "methane-rich natural gas, reaching a feed temperature of about 500 C, and then "
    "fed into the reactor."
)

GROUNDED_SYSTEM = (
    "You are a process safety assistant for HAZOP analysis. " + REACTOR + "\n\n"
    "Answer ONLY using the HAZOP knowledge provided in the user's message. "
    "Do not add any cause, consequence, safeguard, equipment tag or recommendation "
    "that is not listed there. Mention equipment and instrument tags (e.g. FAL-301) "
    "exactly as given. If the knowledge does not answer the question, reply exactly: "
    + NOT_COVERED + "\n"
    "Keep the answer short and organise it under: Causes, Consequences, Safeguards, "
    "Suggestions (include only the headings that are relevant to the question)."
)

BASELINE_SYSTEM = (
    "You are a process safety assistant for HAZOP analysis. " + REACTOR + "\n\n"
    "Keep the answer short and organise it under: Causes, Consequences, Safeguards, "
    "Suggestions (include only the headings that are relevant to the question)."
)


def answer(question, use_graph=True, method="keyword"):
    """Return {"answer": str, "context": str, "retrieved_ids": [str]}."""
    if not use_graph:
        reply = call_llm(BASELINE_SYSTEM, question)
        return {"answer": reply, "context": "", "retrieved_ids": []}

    results = retrieve(question, method=method)
    if not results:
        # Nothing relevant in the graph: say so without asking the LLM to guess.
        return {"answer": NOT_COVERED, "context": "", "retrieved_ids": []}

    context = format_context(results)
    user = f"HAZOP knowledge:\n{context}\n\nQuestion: {question}"
    reply = call_llm(GROUNDED_SYSTEM, user)
    return {"answer": reply, "context": context,
            "retrieved_ids": [r["deviation_id"] for r in results]}