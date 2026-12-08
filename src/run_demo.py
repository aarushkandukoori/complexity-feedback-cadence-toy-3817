"""Entry point for the toy demo. Run from the repo root:

    python3 src/run_demo.py

This is a toy illustration on synthetic data. It sweeps two design knobs of a
simulated complexity report in a toy growing codebase:
  1. report cadence (every 1, 4, 16, 64 turns, or never) with flag limit 6,
  2. flag limit (4 to 14) with a report every turn,
and measures erosion (share of total CC in functions with CC above 10).

Inspired by Chapados et al., Metrics-in-the-Loop: Complexity Feedback Reshapes
Agent-Written Code (arXiv:2611.23817). The toy does not reproduce or test any
result from that paper.

The simulation and statistics use only the standard library. The figure is
drawn with matplotlib when it is installed, otherwise with a small built-in
PNG writer (src/png_plot.py). results.json does not depend on which is used.
"""

import json
import math
import os

from toy_codebase import simulate

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAVE_MPL = True
except Exception:  # matplotlib (or its numpy dependency) not installed
    HAVE_MPL = False

N_SEEDS = 100
N_TURNS = 250
CUTOFF = 10
DEFAULT_LIMIT = 6
INTERVALS = [1, 4, 16, 64, None]
LIMITS = [4, 6, 8, 10, 12, 14]


def mean_se(vals):
    n = len(vals)
    m = sum(vals) / n
    var = sum((v - m) ** 2 for v in vals) / (n - 1)
    return m, math.sqrt(var / n)


def run_config(interval, limit):
    """Run all seeds for one setting. Returns (trajectories, refactor counts)."""
    trajs, refs = [], []
    for s in range(N_SEEDS):
        tr, nr = simulate(s, n_turns=N_TURNS, interval=interval,
                          limit=limit, cutoff=CUTOFF)
        trajs.append(tr)
        refs.append(nr)
    return trajs, refs


def summarize(trajs, refs, with_curve=False):
    per_seed = [sum(tr) / len(tr) for tr in trajs]  # trajectory-mean erosion
    m, se = mean_se(per_seed)
    out = dict(mean=m, se=se, refactors=sum(refs) / len(refs))
    if with_curve:
        n = len(trajs)
        out["curve"] = [sum(tr[t] for tr in trajs) / n for t in range(N_TURNS)]
    return out


def label(interval):
    """Readable name for a cadence setting."""
    if interval is None:
        return "no report"
    if interval == 1:
        return "report every turn"
    return f"report every {interval} turns"


def figure_mpl(path, turns, cadence, limits):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.5, 4.5), dpi=120)
    styles = {1: ("black", "-", 1.4), 4: ("black", "--", 1.4),
              16: ("black", "-.", 1.4), 64: ("black", ":", 1.8),
              None: ("0.6", "-", 2.5)}
    for iv in INTERVALS:
        col, ls, lw = styles[iv]
        ax1.plot(turns, cadence[iv]["curve"], color=col, ls=ls, lw=lw,
                 label=label(iv))
    ax1.set_xlabel("turn")
    ax1.set_ylabel(f"erosion (share of CC in functions > {CUTOFF})")
    ax1.set_title(f"Report cadence (limit {DEFAULT_LIMIT})", fontsize=9)
    ax1.set_ylim(0, 1)
    ax1.legend(fontsize=7, loc="center right")

    xs = list(LIMITS)
    ys = [limits[l]["mean"] for l in LIMITS]
    es = [2 * limits[l]["se"] for l in LIMITS]
    ax2.errorbar(xs, ys, yerr=es, color="black", marker="o", capsize=3,
                 label="mean erosion (2 se bars)")
    ax2.axvline(CUTOFF, color="0.5", ls=":", label=f"erosion cutoff ({CUTOFF})")
    ax2.set_xlabel("flag limit in report")
    ax2.set_ylabel("trajectory-mean erosion")
    ax2.set_title("Flag limit (report every turn)", fontsize=9)
    ax2.legend(fontsize=7, loc="upper left")

    fig.suptitle(f"Toy codebase growth on synthetic data ({N_SEEDS} seeds)",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def figure_builtin(path, turns, cadence, limits):
    from png_plot import Canvas, Axes, nice_ticks, BLACK

    gray = (153, 153, 153)
    styles = {1: (BLACK, 1, None), 4: (BLACK, 1, (8, 5)),
              16: (BLACK, 1, (8, 4, 2, 4)), 64: (BLACK, 2, (2, 4)),
              None: (gray, 3, None)}
    cv = Canvas(900, 540)
    cv.text(450, 8, f"Toy codebase growth on synthetic data ({N_SEEDS} seeds)",
            BLACK, 2, "center")

    ax1 = Axes(cv, (95, 62, 430, 455), (0, N_TURNS), (0.0, 1.0))
    ax1.frame(nice_ticks(0, N_TURNS), nice_ticks(0.0, 1.0),
              lambda v: str(int(round(v))), lambda v: f"{v:.1f}",
              "turn", f"erosion (share of CC in functions > {CUTOFF})",
              f"Report cadence (limit {DEFAULT_LIMIT})")
    for iv in INTERVALS:
        col, wd, dash = styles[iv]
        ax1.plot(turns, cadence[iv]["curve"], col, wd, dash)
    ax1.legend([(label(iv),) + styles[iv] + (False,) for iv in INTERVALS],
               loc="center right")

    ys = [limits[l]["mean"] for l in LIMITS]
    es = [2 * limits[l]["se"] for l in LIMITS]
    lo = max(0.0, min(y - e for y, e in zip(ys, es)) - 0.05)
    hi = min(1.0, max(y + e for y, e in zip(ys, es)) + 0.05)
    if hi - lo < 0.1:
        hi = min(1.0, lo + 0.1)
    ax2 = Axes(cv, (555, 62, 880, 455), (LIMITS[0] - 1, LIMITS[-1] + 1),
               (lo, hi))
    ax2.frame(LIMITS, nice_ticks(lo, hi), lambda v: str(int(v)),
              lambda v: f"{v:.2f}", "flag limit in report",
              "trajectory-mean erosion", "Flag limit (report every turn)")
    ax2.vline(CUTOFF, (128, 128, 128), (2, 3))
    ax2.errorbar(LIMITS, ys, es, BLACK)
    ax2.legend([("mean erosion (2 se bars)", BLACK, 1, None, True),
                (f"erosion cutoff ({CUTOFF})", (128, 128, 128), 1, (2, 3),
                 False)], loc="upper left")
    cv.save(path)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, "results")
    os.makedirs(out_dir, exist_ok=True)

    # Sweep 1: report cadence, flag limit fixed.
    cadence = {}
    for iv in INTERVALS:
        trajs, refs = run_config(iv, DEFAULT_LIMIT)
        cadence[iv] = summarize(trajs, refs, with_curve=True)

    # Sweep 2: flag limit, report every turn.
    limits = {}
    for lim in LIMITS:
        trajs, refs = run_config(1, lim)
        limits[lim] = summarize(trajs, refs)

    # Plain-text summary.
    print("Toy illustration on synthetic data")
    print(f"{N_SEEDS} seeds, {N_TURNS} turns, erosion = share of CC in "
          f"functions with CC > {CUTOFF}")
    print(f"\nSweep 1: report cadence (flag limit {DEFAULT_LIMIT})")
    for iv in INTERVALS:
        c = cadence[iv]
        print(f"  {label(iv):<24s} mean erosion {c['mean']:.3f} "
              f"(se {c['se']:.3f}), refactors {c['refactors']:.1f}")
    print("\nSweep 2: flag limit (report every turn)")
    for lim in LIMITS:
        c = limits[lim]
        print(f"  limit {lim:<3d} mean erosion {c['mean']:.3f} "
              f"(se {c['se']:.3f}), refactors {c['refactors']:.1f}")

    # Flat results file (at most 12 keys).
    results = {
        "n_seeds": N_SEEDS,
        "eros_none": round(cadence[None]["mean"], 4),
        "eros_every1": round(cadence[1]["mean"], 4),
        "eros_every4": round(cadence[4]["mean"], 4),
        "eros_every16": round(cadence[16]["mean"], 4),
        "eros_every64": round(cadence[64]["mean"], 4),
        "eros_limit8": round(limits[8]["mean"], 4),
        "eros_limit10": round(limits[10]["mean"], 4),
        "eros_limit12": round(limits[12]["mean"], 4),
        "eros_limit14": round(limits[14]["mean"], 4),
        "refac_every1": round(cadence[1]["refactors"], 2),
        "refac_every64": round(cadence[64]["refactors"], 2),
    }
    with open(os.path.join(out_dir, "results.json"), "w") as f:
        json.dump(results, f, indent=2)

    # Figure: 900 x 540 px, grayscale friendly.
    turns = list(range(1, N_TURNS + 1))
    fig_path = os.path.join(out_dir, "figure.png")
    if HAVE_MPL:
        figure_mpl(fig_path, turns, cadence, limits)
        renderer = "matplotlib"
    else:
        figure_builtin(fig_path, turns, cadence, limits)
        renderer = "built-in PNG writer (matplotlib not installed)"
    print(f"\nWrote results/results.json and results/figure.png "
          f"(figure via {renderer})")


if __name__ == "__main__":
    main()
