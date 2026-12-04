"""Phase 2: build the HAZOP knowledge graph from the Phase 1 CSV.

Structure follows CONTRACT.md section 3, which mirrors the reference paper
(Li & Zhao 2025, Sec. 2.3.4): every HAZOP result hangs directly off its deviation.

    EQ  -has_parameter-> PAR
    PAR -has_deviation-> DEV
    DEV -has_guideword-> GW
    DEV -caused_by->     CAU   \
    DEV -results_in->    CON    > the three relations the paper predicts
    DEV -prevented_by->  SAF   /
    DEV -recommends->    SUG

With --link-tags (on by default) equipment and instrument tags found in the text
(P0301, V0301, FV-301, FAL-301, ...) become their own nodes, linked with
CAU/SAF -related_to-> tag. This mirrors the paper's entity linking (Sec. 2.2.2).

Usage:
    python src/build_graph.py                       # data/hazop_entries.csv -> data/hazop_graph.*
    python src/build_graph.py --csv X.csv --out Y   # writes Y.json, Y.graphml, Y_triplets.csv
    python src/build_graph.py --no-link-tags
"""
import argparse
import csv
import json
import re
from collections import Counter

import networkx as nx

PREFIX = {"equipment": "EQ", "parameter": "PAR", "guideword": "GW", "deviation": "DEV",
          "cause": "CAU", "consequence": "CON", "safeguard": "SAF", "suggestion": "SUG",
          "instrument": "INST"}
HAZOP_RESULT_RELATIONS = ("caused_by", "results_in", "prevented_by")

# Equipment tags: letter(s) + 4 digits, optional suffix letter (P0301, P0301B, V0302, E0302, R0301).
EQUIP_TAG = re.compile(r"\b([A-Z]{1,2}\d{4}[A-Z]?)\b")
# Instrument / valve tags: letters-dash-digits (FV-301, SV-301, FAL-301, TIC-302, PAL-302).
INST_TAG = re.compile(r"\b([A-Z]{2,4}-\d{3})\b")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def split_items(cell):
    return [x.strip() for x in cell.split(";") if x.strip()]


def build(rows, link_tags=True):
    G = nx.DiGraph()

    def node(node_id, node_type, label):
        if node_id not in G:
            G.add_node(node_id, type=node_type, label=label)
        return node_id

    def edge(u, v, relation, row_id):
        if G.has_edge(u, v):
            if row_id not in G[u][v]["rows"]:
                G[u][v]["rows"].append(row_id)
        else:
            G.add_edge(u, v, relation=relation, rows=[row_id])

    # equipment tag -> main equipment node, e.g. R0301 -> EQ:reactor_r0301
    main_equipment = {}
    for r in rows:
        for tag in EQUIP_TAG.findall(r["equipment"]):
            main_equipment[tag] = f"EQ:{slug(r['equipment'])}"

    def link(src, text, row_id):
        if not link_tags:
            return
        for tag in EQUIP_TAG.findall(text):
            target = main_equipment.get(tag) or node(f"EQ:{slug(tag)}", "equipment", tag)
            edge(src, target, "related_to", row_id)
        for tag in INST_TAG.findall(text):
            edge(src, node(f"INST:{slug(tag)}", "instrument", tag), "related_to", row_id)

    for r in rows:
        rid = r["row_id"]
        e, p, g = slug(r["equipment"]), slug(r["parameter"]), slug(r["guideword"])
        eq = node(f"EQ:{e}", "equipment", r["equipment"])
        par = node(f"PAR:{e}|{p}", "parameter", r["parameter"])
        gw = node(f"GW:{g}", "guideword", r["guideword"])
        dev = node(f"DEV:{e}|{p}|{g}", "deviation", r["deviation"])
        edge(eq, par, "has_parameter", rid)
        edge(par, dev, "has_deviation", rid)
        edge(dev, gw, "has_guideword", rid)

        cau = node(f"CAU:{slug(r['cause'])}", "cause", r["cause"])
        edge(dev, cau, "caused_by", rid)
        link(cau, r["cause"], rid)
        for text in split_items(r["consequence"]):
            edge(dev, node(f"CON:{slug(text)}", "consequence", text), "results_in", rid)
        for text in split_items(r["safeguard"]):
            saf = node(f"SAF:{slug(text)}", "safeguard", text)
            edge(dev, saf, "prevented_by", rid)
            link(saf, text, rid)
        for text in split_items(r["suggestion"]):
            edge(dev, node(f"SUG:{slug(text)}", "suggestion", text), "recommends", rid)
    return G


def check(G, rows):
    """Structural checks. Returns a list of problems (empty = OK)."""
    problems = []
    for n, d in G.nodes(data=True):
        if "type" not in d or "label" not in d:
            problems.append(f"{n} missing type/label")
        elif not n.startswith(PREFIX[d["type"]] + ":"):
            problems.append(f"{n} prefix does not match type {d['type']}")
    for u, v, d in G.edges(data=True):
        if not d.get("rows"):
            problems.append(f"edge {u}->{v} has no rows")
    for n, d in G.nodes(data=True):
        if d["type"] == "deviation":
            rels = Counter(G[n][m]["relation"] for m in G.successors(n))
            for rel in HAZOP_RESULT_RELATIONS:
                if rels[rel] == 0:
                    problems.append(f"{n} has no '{rel}' edge")
    # every CSV row must be fully recoverable from the graph
    for r in rows:
        rid = r["row_id"]
        dev = f"DEV:{slug(r['equipment'])}|{slug(r['parameter'])}|{slug(r['guideword'])}"
        got = {G.nodes[m]["label"] for m in G.successors(dev) if rid in G[dev][m]["rows"]
               and G[dev][m]["relation"] in HAZOP_RESULT_RELATIONS + ("recommends",)}
        want = {r["cause"], *split_items(r["consequence"]), *split_items(r["safeguard"]),
                *split_items(r["suggestion"])}
        if got != want:
            problems.append(f"row {rid}: graph gives {got ^ want} differently")
    if not nx.is_weakly_connected(G):
        problems.append(f"graph has {nx.number_weakly_connected_components(G)} disconnected pieces")
    return problems


def save(G, out):
    with open(f"{out}.json", "w", encoding="utf-8") as f:
        json.dump(nx.node_link_data(G, edges="links"), f, indent=1, ensure_ascii=False)
    # GraphML cannot store lists, so rows become a comma-separated string there
    H = G.copy()
    for _, _, d in H.edges(data=True):
        d["rows"] = ",".join(d["rows"])
    nx.write_graphml(H, f"{out}.graphml")
    # plain triplets (head, relation, tail) - the paper's representation, for Phase 5
    with open(f"{out}_triplets.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["head", "relation", "tail", "head_label", "tail_label", "rows"])
        for u, v, d in sorted(G.edges(data=True)):
            w.writerow([u, d["relation"], v, G.nodes[u]["label"], G.nodes[v]["label"],
                        ",".join(d["rows"])])


def load(path):
    """Helper for later phases: load the graph saved by this script."""
    with open(path, encoding="utf-8") as f:
        return nx.node_link_graph(json.load(f), edges="links")


def summary(G):
    types = Counter(d["type"] for _, d in G.nodes(data=True))
    rels = Counter(d["relation"] for _, _, d in G.edges(data=True))
    print(f"Nodes: {G.number_of_nodes()}   Edges (triplets): {G.number_of_edges()}")
    print("  node types: " + ", ".join(f"{t} {n}" for t, n in types.most_common()))
    print("  relations : " + ", ".join(f"{r} {n}" for r, n in rels.most_common()))
    print(f"  HAZOP-result triplets (caused_by/results_in/prevented_by): "
          f"{sum(rels[r] for r in HAZOP_RESULT_RELATIONS)}")
    hubs = sorted((n for n, d in G.nodes(data=True) if d["type"] != "deviation"),
                  key=lambda n: -G.in_degree(n))[:5]
    print("  most connected items: " + "; ".join(
        f"{G.nodes[n]['label']} ({G.in_degree(n)})" for n in hubs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="data/hazop_entries.csv")
    ap.add_argument("--out", default="data/hazop_graph")
    ap.add_argument("--no-link-tags", action="store_true")
    a = ap.parse_args()

    with open(a.csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    G = build(rows, link_tags=not a.no_link_tags)
    problems = check(G, rows)
    summary(G)
    if problems:
        print(f"\n{len(problems)} PROBLEM(S):")
        for p in problems:
            print("  -", p)
        raise SystemExit(1)
    save(G, a.out)
    print(f"\nAll checks passed. Saved {a.out}.json, {a.out}.graphml, {a.out}_triplets.csv")


if __name__ == "__main__":
    main()
