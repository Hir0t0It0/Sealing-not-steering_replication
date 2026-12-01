"""Draw Figures 2-6 of the main text.

Figs. 2, 5 and 6 (formerly Tables 1, 3 and 4) read sources/exhibits.json; Figs. 3 and 4 (formerly
Table 2, split on 30 Nov 2026 so that Section 4.2 shows adoption and Section 4.3 the draft submitters and
UNSCRA negotiating leads) read replication_results/meeting_adoption.csv.

The tables in Section 4 and Section 5 reported adjusted differences with 95%
intervals as text.  At the co-authors' request (comments on main_manuscript_v2,
2026-11-29) they are shown as coefficient plots instead.  The numbers are read
from sources/exhibits.json, which code/build_exhibits.py writes from the
estimate files, so the figures show exactly the values the tables showed.

Output: figures/Fig2.png ... Fig6.png (600 dpi) and matching PDFs.
Run from the package root:  python code/build_result_figures.py
"""
import json
import re
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXHIBITS = json.loads((ROOT / "sources" / "exhibits.json").read_text(encoding="utf-8"))["tables"]
OUT = ROOT / "figures"

NAVY = "#1f3a53"      # same navy and orange as Fig. 1
ORANGE = "#b0500f"
INK = "#1a1a1a"
MUTED = "#555555"
GRID = "#e6e6e6"
ZERO = "#8a8a8a"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8, "axes.labelsize": 8,
    "axes.titlesize": 8.5, "xtick.labelsize": 7.5, "ytick.labelsize": 8,
    "axes.edgecolor": "#444444", "axes.linewidth": .6,
    "xtick.color": "#444444", "ytick.color": INK,
    "figure.facecolor": "white", "axes.facecolor": "white",
    "savefig.facecolor": "white", "pdf.fonttype": 42,
})

NUM = re.compile(r"[−-]?\d+(?:\.\d+)?")


def nums(cell):
    return [float(x.replace("−", "-")) for x in NUM.findall(cell)]


def ci(cell):
    est, low, high = nums(cell)
    return est, low, high


def fmt(x, digits):
    return f"{x:.{digits}f}".replace("-", "−")


def rows(key):
    return EXHIBITS[key]["rows"][1:]


def style(ax, xlabel):
    ax.axvline(0, color=ZERO, linewidth=.7, zorder=1)
    ax.grid(axis="x", color=GRID, linewidth=.6, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(xlabel)


def interval(ax, y, est, low, high, color=NAVY, filled=True, marker="o", size=5.5):
    ax.plot([low, high], [y, y], color=color, linewidth=1.3, solid_capstyle="butt", zorder=3)
    for end in (low, high):
        ax.plot([end, end], [y - .09, y + .09], color=color, linewidth=1.0, zorder=3)
    ax.plot(est, y, marker, color=color, markersize=size, markeredgewidth=1.1,
            markerfacecolor=color if filled else "white", zorder=4)


def panel_title(ax, letter, text):
    ax.set_title(f"{letter}   {text}", loc="left", fontweight="bold", pad=6)


def save(fig, name):
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=600, bbox_inches="tight")
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


# Fig. 2 (formerly Table 1): premeeting rise by representative role --------------
def fig2():
    data = rows("roles")
    labels = ["Senior chair vs.\nsenior attendee", "Senior chair vs.\nno senior record",
              "Senior attendee vs.\nno senior record", "Senior chair vs.\nresident chair"]
    assert [r[0] for r in data] == ["Senior chair vs. senior attendee", "Senior chair vs. no senior record",
                                    "Senior attendee vs. no senior record", "Senior chair vs. resident chair"]
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 2.6), sharey=True, sharex=True)
    ys = list(range(len(data)))[::-1]
    for ax, col, letter, title in [(axes[0], 1, "A", "All discussions"),
                                   (axes[1], 2, "B", "No resolution or presidential statement")]:
        for y, r in zip(ys, data):
            interval(ax, y, *ci(r[col]))
        style(ax, "Difference in premeeting rise,\nlog(1 + related meetings)")
        panel_title(ax, letter, title)
        ax.set_xlim(-.13, .25)
        ax.set_xticks([-.1, 0, .1, .2])
    axes[0].set_yticks(ys)
    axes[0].set_yticklabels(labels)
    axes[0].set_ylim(-.6, len(data) - .4)
    fig.tight_layout(w_pad=2.5)
    save(fig, "Fig2")


# Adoption estimates (replication_results/meeting_adoption.csv, written by code/replicate_from_csv.py) ----
def adoption_rows(sample, outcomes):
    df = pd.read_csv(ROOT / "replication_results" / "meeting_adoption.csv")
    out = []
    for key, label in outcomes:
        r = df[(df["sample"] == sample) & (df["outcome"] == key)]
        assert len(r) == 1, (sample, key)
        r = r.iloc[0]
        out.append((label, r.other_mean, r.senior_mean, r.estimate, r.low, r.high))
    return out


def adoption_figure(groups, name, xlim_a, ticks_a, xlim_b, ticks_b, height, legend_loc="lower right"):
    """Panel A: unadjusted shares (other vs senior); panel B: adjusted difference with 95% interval.
    groups: list of (group label or None, rows)."""
    ys, labels, data, heads, y = [], [], [], [], 0.0
    for gi, (head, rws) in enumerate(groups):
        if gi:
            y += .55
        if head:
            heads.append((y, head))
        for row in rws:
            ys.append(y)
            labels.append(row[0])
            data.append(row)
            y += 1
    top = max(ys)
    ys = [top - v for v in ys]
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.9, height), sharey=True,
                               gridspec_kw={"width_ratios": [1, 1.15]})
    span_a = xlim_a[1] - xlim_a[0]
    for yy, (_, other, senior, est, low, high) in zip(ys, data):
        a.plot([other, senior], [yy, yy], color="#c9c9c9", linewidth=1.2, zorder=2)
        a.plot(other, yy, "o", color=ORANGE, markerfacecolor="white", markeredgewidth=1.2,
               markersize=5.5, zorder=4)
        a.plot(senior, yy, "o", color=NAVY, markersize=5.5, zorder=4)
        off = .026 * span_a
        hi_is_senior = senior >= other
        a.text(max(other, senior) + off, yy, fmt(senior if hi_is_senior else other, 1), va="center",
               ha="left", fontsize=7, color=INK if hi_is_senior else MUTED)
        a.text(min(other, senior) - off, yy, fmt(other if hi_is_senior else senior, 1), va="center",
               ha="right", fontsize=7, color=MUTED if hi_is_senior else INK)
        interval(b, yy, est, low, high)
        b.text(high + .02 * (xlim_b[1] - xlim_b[0]), yy, fmt(est, 2), va="center", ha="left",
               fontsize=7, color=INK)
    style(a, "Meetings adopting (%)")
    a.set_xlim(*xlim_a)
    a.set_xticks(ticks_a)
    panel_title(a, "A", "Share of meetings adopting")
    a.plot([], [], "o", color=ORANGE, markerfacecolor="white", markeredgewidth=1.2, label="Other chairs")
    a.plot([], [], "o", color=NAVY, label="Senior chairs")
    a.legend(loc=legend_loc, frameon=False, fontsize=7, handletextpad=.3, borderaxespad=.2)
    style(b, "Adjusted difference (percentage points)")
    b.set_xlim(*xlim_b)
    b.set_xticks(ticks_b)
    panel_title(b, "B", "Senior minus other chairs")
    a.set_yticks(ys)
    a.set_yticklabels(labels)
    a.set_ylim(min(ys) - .6, max(ys) + .6)
    for hy, head in heads:
        yy = top - hy + .5
        for ax in (a, b):
            if hy > 0:
                ax.axhline(yy + .5, color="#cccccc", linewidth=.6, linestyle=(0, (2, 2)))
        a.text(xlim_a[0], yy, head, fontsize=7, color=MUTED, va="bottom", ha="left", style="italic")
    if heads:
        a.set_ylim(min(ys) - .6, max(ys) + .95)
    fig.tight_layout(w_pad=2.0)
    save(fig, name)


# Fig. 3 (Section 4.2): adoption at the focal meeting ---------------------------
def fig3():
    rows_ = adoption_rows("submitters, 1990-2026", [
        ("resolution or presidential statement", "Resolution or presidential\nstatement"),
        ("any resolution", "Any resolution"),
        ("presidential statement only", "Presidential statement only")])
    adoption_figure([(None, rows_)], "Fig3", (-6, 45), [0, 10, 20, 30, 40], (-4, 36), [0, 10, 20, 30], 2.0,
                    legend_loc="center right")


# Fig. 4 (Section 4.3): resolutions by draft submitter and negotiating lead -----
def fig4():
    submit = adoption_rows("submitters, 1990-2026", [
        ("presiding state", "Presiding state submitted"),
        ("other only", "Other submitters only"),
        ("unknown", "Submitter unknown")])
    lead = adoption_rows("UNSCRA leads, 2008-2023", [
        ("presiding state", "Presiding state among leads"),
        ("other only", "Other leads only")])
    adoption_figure([("By draft submitter, 1990–2026", submit),
                     ("By negotiating lead (UNSCRA), 2008–2023", lead)],
                    "Fig4", (-2, 16), [0, 5, 10, 15], (-4, 19), [0, 5, 10, 15], 3.2)


# Fig. 5 (Section 4.4, formerly Table 3): senior representation of other governments
def fig5():
    data = {r[0].strip(): r for r in rows("participation")}
    panels = [
        ("A", "Other states with a senior officeholder (number)",
         [("Other states with a senior officeholder", "All other states"),
          ("Council members", "Council members"), ("Nonmembers", "Nonmembers")], (-.3, 4.6)),
        ("B", "Senior representation (percentage points)",
         [("At least one other senior state (pp)", "At least one other\nsenior state"),
          ("Nonpresiding Council member sends a senior officeholder (pp)",
           "Nonpresiding member sends\na senior officeholder")], (-3, 64)),
        ("C", "Nonmember states taking the floor (number)",
         [("Nonmember states taking the floor", "Nonmember speakers")], (-1, 21)),
    ]
    fig, axes = plt.subplots(3, 1, figsize=(6.2, 4.6),
                             gridspec_kw={"height_ratios": [3, 2, 1.15]})
    for ax, (letter, title, items, xlim) in zip(axes, panels):
        n = len(items)
        for i, (key, _) in enumerate(items):
            y = n - 1 - i
            r = data[key]
            interval(ax, y + .16, *ci(r[3]), filled=False)
            est, low, high = ci(r[4])
            interval(ax, y - .16, est, low, high)
            span = xlim[1] - xlim[0]
            ax.text(high + .012 * span, y - .16, fmt(est, 2 if span < 30 else 1),
                    va="center", ha="left", fontsize=7, color=INK)
        style(ax, "")
        ax.set_xlim(*xlim)
        ax.set_yticks(range(n))
        ax.set_yticklabels([lab for _, lab in items][::-1])
        ax.set_ylim(-.6, n - .4)
        if letter == "C":
            ax.set_xticks([0, 5, 10, 15, 20])
        panel_title(ax, letter, title)
    axes[0].plot([], [], "o", color=NAVY, markerfacecolor="white", markeredgewidth=1.1,
                 label="Same presidency month")
    axes[0].plot([], [], "o", color=NAVY, label="Adding agenda heading")
    axes[0].legend(loc="lower right", frameon=False, fontsize=7, handletextpad=.3)
    axes[-1].set_xlabel("Adjusted difference, senior minus other chairs")
    fig.tight_layout(h_pad=1.0)
    save(fig, "Fig5")


# Fig. 6 (Section 5, formerly Table 4): later citations ----------------------------
def fig6():
    data = rows("citations")
    titles = ["Other citing states, 1 year", "Other citing states, 3 years",
              "Interventions by other participants, 3 years",
              "Adopting state’s citing interventions, 1 year"]
    specs = ["None", "Year", "+ Adopting\npresident", "+ Agenda\nheading"]
    fig, grid = plt.subplots(2, 2, figsize=(6.9, 4.6), sharey=True)
    axes = grid.ravel()
    for k, (ax, r, t) in enumerate(zip(axes, data, titles)):
        for j in range(4):
            est, low, high = ci(r[j + 1])
            color = NAVY if j == 3 else "#7d8b99"
            ax.plot([j, j], [low, high], color=color, linewidth=1.3, zorder=3)
            for end in (low, high):
                ax.plot([j - .09, j + .09], [end, end], color=color, linewidth=1.0, zorder=3)
            ax.plot(j, est, "o", color=color, markersize=5.5, zorder=4)
        ax.axhline(0, color=ZERO, linewidth=.7, zorder=1)
        ax.grid(axis="y", color=GRID, linewidth=.6, zorder=0)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.set_xticks(range(4))
        ax.set_xticklabels(specs, fontsize=7.2)
        ax.set_xlim(-.5, 3.5)
        ax.set_title(f"{'ABCD'[k]}   {t}", loc="left", fontweight="bold", fontsize=7.5, pad=6)
    axes[0].set_ylabel("Senior-chair difference,\nlog(1 + count)")
    axes[0].set_ylim(-.25, 1.85)
    fig.supxlabel("Fixed effects, added cumulatively", fontsize=8)
    fig.tight_layout(w_pad=2.0, h_pad=1.5)
    save(fig, "Fig6")


if __name__ == "__main__":
    fig2()
    fig3()
    fig4()
    fig5()
    fig6()
    print("wrote", ", ".join(f"Fig{i}" for i in range(2, 7)), "to", OUT)
