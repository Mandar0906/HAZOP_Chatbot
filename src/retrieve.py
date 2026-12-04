"""Phase 3: search step.
Takes a plain-English question, finds the matching deviation(s) in the HAZOP
knowledge graph, and returns everything attached to them.
"""
import re
import sys

from build_graph import load

GRAPH_PATH = "data/hazop_graph.json"

# A deviation must share at least this many keywords with the question to count.
# 1 is too loose: "agitator motor fails" would match on "fails" alone.
MIN_SCORE = 2

# Filler words that carry no meaning for matching.
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "be", "to", "of", "in", "on", "for", "if",
    "and", "or", "what", "which", "who", "why", "how", "when", "does", "do", "happens",
    "happen", "would", "could", "can", "will", "it", "its", "this", "that", "there",
    "about", "with", "into", "from", "get", "gets", "at", "all", "too", "much",
}

# Everyday words -> words that appear in the graph (like the paper's synonym table, Table 7).
SYNONYMS = {
    "overheat": ["high", "temperature"],
    "overheating": ["high", "temperature"],
    "hot": ["high", "temperature"],
    "cold": ["low", "temperature"],
    "fails": ["malfunctioned"],
    "fail": ["malfunctioned"],
    "breaks": ["malfunctioned"],
    "trips": ["malfunctioned"],
    "stuck": ["malfunctioned"],
    "stops": ["malfunctioned", "no"],
    "leaks": ["leakage"],
    "leak": ["leakage"],
    "blocked": ["blockage"],
    "drop": ["low"],
    "drops": ["low"],
}

def tokenize(text):
    """Sentence -> list of keywords (lowercase, no filler words, synonyms added)."""
    words = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", text.lower())
    keywords = []
    for w in words:
        if w in STOPWORDS:
            continue
        keywords.append(w)
        keywords.extend(SYNONYMS.get(w, []))
    return keywords

def deviation_text(G, dev):
    """All the text describing one deviation: its label, parameter, guideword and causes."""
    parts = [G.nodes[dev]["label"]]
    for p in G.predecessors(dev):                      # the parameter points into the deviation
        parts.append(G.nodes[p]["label"])
    for n in G.successors(dev):
        if G[dev][n]["relation"] in ("has_guideword", "caused_by"):
            parts.append(G.nodes[n]["label"])
    return " ".join(parts)

RELATION_TO_KEY = {"caused_by": "causes", "results_in": "consequences",
                   "prevented_by": "safeguards", "recommends": "suggestions"}


def collect(G, dev):
    """Everything attached to one deviation, grouped by relation."""
    result = {"deviation_id": dev, "deviation": G.nodes[dev]["label"],
              "parameter": "", "guideword": "",
              "causes": [], "consequences": [], "safeguards": [], "suggestions": []}
    for p in G.predecessors(dev):
        result["parameter"] = G.nodes[p]["label"]
    for n in G.successors(dev):
        relation = G[dev][n]["relation"]
        if relation == "has_guideword":
            result["guideword"] = G.nodes[n]["label"]
        elif relation in RELATION_TO_KEY:
            result[RELATION_TO_KEY[relation]].append(G.nodes[n]["label"])
    return result

def retrieve(question, graph_path=GRAPH_PATH, k=3, method="keyword"):
    """Return up to k best-matching deviations (best first), or [] if nothing matches."""
    if method != "keyword":
        raise NotImplementedError("Only keyword search is implemented.")
    G = load(graph_path)
    q_words = set(tokenize(question))

    scored = []
    for node, data in G.nodes(data=True):
        if data["type"] != "deviation":
            continue
        d_words = set(tokenize(deviation_text(G, node)))
        score = len(q_words & d_words)                 # number of shared keywords
        if score >= MIN_SCORE:
            scored.append((score, node))

    scored.sort(key=lambda x: x[0], reverse=True)
    results = []
    for score, node in scored[:k]:
        r = collect(G, node)
        r["score"] = float(score)
        results.append(r)
    return results

def format_context(results):
    """Turn retrieve() output into plain text for the chatbot prompt."""
    blocks = []
    for r in results:
        blocks.append(
            f"Deviation: {r['deviation']}\n"
            f"Causes: {'; '.join(r['causes'])}\n"
            f"Consequences: {'; '.join(r['consequences'])}\n"
            f"Safeguards: {'; '.join(r['safeguards'])}\n"
            f"Suggestions: {'; '.join(r['suggestions'])}"
        )
    return "\n\n".join(blocks)


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "What happens if the feed pump fails?"
    results = retrieve(question)
    print(f"Question: {question}\n")
    if not results:
        print("No match - this is not covered in the hazard knowledge graph.")
    for r in results:
        print(f"[score {r['score']:.0f}] {r['deviation_id']}")
    print("\n" + format_context(results))

