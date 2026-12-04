"""Phase 2 figures for the report.

fig_graph_overview.png      all 7 deviations with their causes, consequences and safeguards
fig_graph_neighbourhood.png one deviation (default: low gas feed flow) with everything attached,
                            including suggestions and linked equipment/instrument tags

Usage: python src/draw_graph.py [--dev DEV:reactor_r0301|gas_feed_flow|less]
"""
import argparse
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch

sys.path.insert(0, os.path.dirname(__file__))
from build_graph import load  # noqa: E402

# Validated categorical palette (fixed order) + a distinct shape per type, so type is
# never shown by colour alone. Tags use neutral gray.
STYLE = {
    "deviation":   ("#2a78d6", "s", "Deviation"),
    "cause":       ("#eb6834", "o", "Cause"),
    "consequence": ("#1baf7a", "D", "Consequence"),
    "safeguard":   ("#eda100", "^", "Safeguard"),
    "suggestion":  ("#e87ba4", "v", "Suggestion"),
    "equipment":   ("#8a8a85", "h", "Equipment tag"),
    "instrument":  ("#8a8a85", "p", "Instrument tag"),
}
INK, MUTED, EDGE = "#1f1f1e", "#5f5e5a", "#c9c8c2"
REL_LABEL = {"caused_by": "caused by", "results_in": "results in", "prevented_by": "prevented by",
             "recommends": "recommends", "related_to": "related to"}


def wrap(text, width):
    return "\n".join(textwrap.wrap(text, width))


def short_dev(label):
    return label.replace(" to reactor R0301", "").replace(" in reactor R0301", "")


def order_by_barycentre(G, items, anchor_y):
    """Place each item near the average height of the deviations it connects to (fewer crossings)."""
    def bary(n):
        ys = [anchor_y[d] for d in G.predecessors(n) if d in anchor_y]
        return sum(ys) / len(ys) if ys else 0
    return sorted(items, key=bary)


def spread(nodes, top, bottom):
    if len(nodes) == 1:
        return {nodes[0]: (top + bottom) / 2}
    step = (top - bottom) / (len(nodes) - 1)
    return {n: top - i * step for i, n in enumerate(nodes)}


def draw_edge(ax, p, q, color=EDGE, lw=0.8, rad=0.0, z=1):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=7, color=color, lw=lw,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=7, shrinkB=7, zorder=z))


def draw_node(ax, xy, ntype, size=90):
    color, marker, _ = STYLE[ntype]
    ax.scatter(*xy, s=size, c=color, marker=marker, edgecolors="white", linewidths=1.5, zorder=3)


def legend(ax, types, loc):
    handles = [Line2D([], [], ls="", marker=STYLE[t][1], color=STYLE[t][0], markersize=8,
                      markeredgecolor="white", label=STYLE[t][2]) for t in types]
    ax.legend(handles=handles, loc=loc, frameon=False, fontsize=9, labelcolor=INK,
              ncol=len(types), handletextpad=0.3, columnspacing=1.2)


def overview(G, path):
    by_type = lambda t: [n for n, d in G.nodes(data=True) if d["type"] == t]
    devs = sorted(by_type("deviation"))
    dev_y = spread(devs, 0.92, 0.08)
    cols = {"cause": 0.0, "deviation": 1.0, "consequence": 2.0, "safeguard": 3.0}
    pos = {d: (cols["deviation"], dev_y[d]) for d in devs}
    for t in ("cause", "consequence", "safeguard"):
        items = order_by_barycentre(G, by_type(t), dev_y)
        pos.update({n: (cols[t], y) for n, y in spread(items, 0.97, 0.03).items()})

    fig, ax = plt.subplots(figsize=(17, 11), dpi=150)
    fig.patch.set_facecolor("white")
    for u, v, d in G.edges(data=True):
        if d["relation"] in ("caused_by", "results_in", "prevented_by") and u in pos and v in pos:
            (x0, y0), (x1, y1) = pos[u], pos[v]
            # draw cause edges right-to-left visually: cause sits left of its deviation
            draw_edge(ax, (x0, y0), (x1, y1), rad=0.0 if d["relation"] != "prevented_by" else -0.08)
    for n, (x, y) in pos.items():
        t = G.nodes[n]["type"]
        draw_node(ax, (x, y), t, size=140 if t == "deviation" else 80)
        label = G.nodes[n]["label"]
        if t == "deviation":
            ax.text(x, y + 0.028, wrap(short_dev(label), 22), ha="center", va="bottom",
                    fontsize=9, color=INK, fontweight="bold", zorder=4)
        elif t == "cause":
            ax.text(x - 0.04, y, wrap(label, 38), ha="right", va="center", fontsize=7.5, color=INK)
        else:
            ax.text(x + 0.04, y, wrap(label, 34), ha="left", va="center", fontsize=7.5, color=INK)
    for t, x in cols.items():
        ax.text(x, 1.04, STYLE[t][2] + "s", ha="center", fontsize=11, color=MUTED, fontweight="bold")
    ax.text(0.5, 1.035, "caused by  →", ha="center", fontsize=8.5, color=MUTED, style="italic")
    ax.text(1.5, 1.035, "results in  →", ha="center", fontsize=8.5, color=MUTED, style="italic")
    ax.text(2.5, 1.035, "prevented by  →", ha="center", fontsize=8.5, color=MUTED, style="italic")
    ax.set_xlim(-1.05, 3.85)
    ax.set_ylim(-0.04, 1.09)
    ax.axis("off")
    n_trip = sum(1 for *_, d in G.edges(data=True)
                 if d["relation"] in ("caused_by", "results_in", "prevented_by"))
    fig.suptitle("HAZOP knowledge graph for reactor R0301", x=0.06, ha="left", y=0.995,
                 fontsize=15, color=INK, fontweight="bold")
    fig.text(0.06, 0.955, f"7 deviations linked to 13 causes, 6 consequences and 10 safeguards "
             f"({n_trip} HAZOP-result triplets). Suggestions and equipment tags omitted for "
             f"readability. Source: Li & Zhao (2025), Table 10.", fontsize=9.5, color=MUTED)
    legend(ax, ["deviation", "cause", "consequence", "safeguard"], "lower center")
    ax.get_legend().set_bbox_to_anchor((0.5, -0.045))
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def neighbourhood(G, dev, path):
    groups = {"cause": [], "consequence": [], "safeguard": [], "suggestion": []}
    for m in G.successors(dev):
        t = G.nodes[m]["type"]
        if t in groups:
            groups[t].append(m)
    # anchor positions: causes left, safeguards right, consequences top, suggestions bottom
    pos = {dev: (0.0, 0.0)}
    pos.update({n: (-1.0, y) for n, y in spread(sorted(groups["cause"]), 0.62, -0.62).items()})
    pos.update({n: (1.0, y) for n, y in spread(sorted(groups["safeguard"]), 0.45, -0.45).items()})
    pos.update({n: (x, 0.95) for n, x in spread(sorted(groups["consequence"]), 0.0, 0.0).items()})
    sugs = sorted(groups["suggestion"])
    pos.update({n: (x, -0.98) for n, x in zip(sugs, [-1.35 + 2.7 * i / max(1, len(sugs) - 1)
                                                    for i in range(len(sugs))])})
    # tags hang off causes (further left) and safeguards (further right)
    tags = []
    for n in groups["cause"] + groups["safeguard"]:
        for t in G.successors(n):
            if G.nodes[t]["type"] in ("equipment", "instrument") and t not in tags:
                tags.append(t)
    left = [t for t in tags if any(p in groups["cause"] for p in G.predecessors(t))
            and not any(p in groups["safeguard"] for p in G.predecessors(t))]
    right = [t for t in tags if t not in left]
    def parent_y(t):  # order tags by the height of what mentions them, so links don't cross
        ys = [pos[q][1] for q in G.predecessors(t) if q in pos]
        return -sum(ys) / len(ys)
    left, right = sorted(left, key=parent_y), sorted(right, key=parent_y)
    pos.update({t: (-1.75, y) for t, y in spread(left, 0.5, -0.5).items()} if left else {})
    pos.update({t: (1.75, y) for t, y in spread(right, 0.6, -0.6).items()} if right else {})

    fig, ax = plt.subplots(figsize=(14, 9), dpi=150)
    fig.patch.set_facecolor("white")
    for u, v, d in G.edges(data=True):
        if u in pos and v in pos and (u == dev or d["relation"] == "related_to"):
            strong = u == dev
            draw_edge(ax, pos[u], pos[v], color="#9c9b94" if strong else EDGE, lw=1.1 if strong else 0.8)
            if strong and d["relation"] != "recommends":
                (x0, y0), (x1, y1) = pos[u], pos[v]
                mx, my = x0 + 0.45 * (x1 - x0), y0 + 0.45 * (y1 - y0)
                ax.text(mx, my, REL_LABEL[d["relation"]], fontsize=7, color=MUTED, ha="center",
                        va="center", style="italic",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"), zorder=2)
    for n, (x, y) in pos.items():
        t = G.nodes[n]["type"]
        draw_node(ax, (x, y), t, size=220 if t == "deviation" else 100)
        lab = G.nodes[n]["label"]
        if n == dev:
            ax.text(x, y - 0.09, wrap(lab, 26), ha="center", va="top", fontsize=10.5,
                    color=INK, fontweight="bold", zorder=4,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none"))
        elif t == "cause":
            ax.text(x, y + 0.055, wrap(lab, 30), ha="center", va="bottom", fontsize=8, color=INK)
        elif t in ("equipment", "instrument"):
            ax.text(x + (0.07 if x > 0 else -0.07), y, lab, ha="left" if x > 0 else "right",
                    va="center", fontsize=8.5, color=INK, fontweight="bold")
        elif t == "safeguard":
            ax.text(x, y + 0.055, wrap(lab, 28), ha="center", va="bottom", fontsize=8, color=INK)
        elif t == "consequence":
            ax.text(x, y + 0.06, wrap(lab, 60), ha="center", va="bottom", fontsize=8.5, color=INK)
        else:
            ax.text(x, y - 0.06, wrap(lab, 26), ha="center", va="top", fontsize=7.5, color=INK)
    ax.text(0.0, -0.62, "recommends", fontsize=7, color=MUTED, ha="center", style="italic",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"), zorder=2)
    ax.set_xlim(-2.2, 2.2)
    ax.set_ylim(-1.32, 1.22)
    ax.axis("off")
    fig.suptitle("One deviation and everything connected to it", x=0.06, ha="left", y=0.99,
                 fontsize=15, color=INK, fontweight="bold")
    fig.text(0.06, 0.945, f"{G.nodes[dev]['label']}: {len(groups['cause'])} causes, "
             f"{len(groups['consequence'])} consequence, {len(groups['safeguard'])} safeguards, "
             f"{len(groups['suggestion'])} suggestions, plus the equipment and instrument tags "
             f"they mention.", fontsize=9.5, color=MUTED)
    used = [t for t in STYLE if any(G.nodes[n]["type"] == t for n in pos)]
    legend(ax, used, "lower center")
    ax.get_legend().set_bbox_to_anchor((0.5, -0.06))
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", default="data/hazop_graph.json")
    ap.add_argument("--dev", default="DEV:reactor_r0301|gas_feed_flow|less")
    ap.add_argument("--outdir", default="figures")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    G = load(a.graph)
    overview(G, os.path.join(a.outdir, "fig_graph_overview.png"))
    neighbourhood(G, a.dev, os.path.join(a.outdir, "fig_graph_neighbourhood.png"))
    print(f"Saved figures to {a.outdir}/")


if __name__ == "__main__":
    main()
