"""Toy model of a codebase that grows one feature per turn.

This is a toy illustration on synthetic data. Nothing here runs a real agent
or parses real code. A "codebase" is a list of integers, one per function,
each being that function's cyclomatic complexity (CC).

Inspired by Chapados et al., Metrics-in-the-Loop: Complexity Feedback Reshapes
Agent-Written Code (arXiv:2611.23817).

Toy rules (every number and rule here is this toy's own choice):
* Each turn adds a feature worth d new decision points, d = 1 + Poisson(0.8).
* With probability p_new the feature becomes a new function with CC 1 + d.
  Otherwise it is added to an existing function chosen with probability
  proportional to CC ** alpha. With alpha > 1 this is a rich-get-richer rule,
  so large functions attract more new code.
* Every `interval` turns a report names the functions changed since the last
  report whose CC exceeds `limit`. Each named function is refactored with
  probability `comply`, by splitting its decision points into the fewest
  helpers that each stay at or below `limit`. Each extra helper adds 1 to
  total CC, since every function has a base complexity of 1.
* Erosion in this toy is the share of total CC held by functions with CC
  above `cutoff` (10 by default).

Standard library only, so it runs without numpy.
"""

import math
import random
from bisect import bisect_right
from itertools import accumulate


def erosion(cc, cutoff=10):
    """Share of total CC held by functions whose CC is above `cutoff`."""
    total = sum(cc)
    if total == 0:
        return 0.0
    return sum(c for c in cc if c > cutoff) / total


def poisson_from_uniform(u, lam):
    """Poisson(lam) draw by CDF inversion of one uniform u in [0, 1).

    Using exactly one uniform per draw keeps the growth stream aligned
    across settings (paired runs).
    """
    k = 0
    p = math.exp(-lam)
    cdf = p
    while u > cdf and k < 100:
        k += 1
        p *= lam / k
        cdf += p
    return k


def split_function(c, limit):
    """Split a function of complexity c into helpers with CC at most `limit`.

    A function with CC c has c - 1 decision points. Each helper keeps a
    balanced share of them and has CC equal to 1 plus its share.
    """
    decisions = c - 1
    pieces = max(1, -(-decisions // (limit - 1)))  # ceiling division
    base, extra = divmod(decisions, pieces)
    return [1 + base + (1 if i < extra else 0) for i in range(pieces)]


def simulate(seed, n_turns=250, interval=1, limit=6, comply=0.8,
             alpha=1.3, p_new=0.2, cutoff=10, n_start=5):
    """Grow one toy codebase and return (erosion after each turn, refactors).

    interval=None means no report is ever delivered. Growth randomness and
    refactor randomness use separate generators, and growth draws exactly
    three uniforms every turn, so different settings share the same stream
    of feature sizes and placement draws for a given seed (paired runs).
    """
    grow = random.Random(2 * seed)
    act = random.Random(2 * seed + 1)
    cc = [grow.randint(1, 3) for _ in range(n_start)]
    w = [c ** alpha for c in cc]   # placement weights, kept in sync with cc
    pending = set()                # functions changed since the last report
    traj = []
    n_refactors = 0

    for t in range(1, n_turns + 1):
        u_d = grow.random()
        u_new = grow.random()
        u_pick = grow.random()
        d = 1 + poisson_from_uniform(u_d, 0.8)
        if u_new < p_new:
            cc.append(1 + d)
            w.append((1 + d) ** alpha)
            idx = len(cc) - 1
        else:
            cw = list(accumulate(w))
            idx = bisect_right(cw, u_pick * cw[-1])
            idx = min(idx, len(cc) - 1)
            cc[idx] += d
            w[idx] = cc[idx] ** alpha
        pending.add(idx)

        # Report step: name changed functions above the limit.
        if interval is not None and t % interval == 0:
            for i in sorted(pending):
                if cc[i] > limit and act.random() < comply:
                    parts = split_function(cc[i], limit)
                    cc[i] = parts[0]
                    w[i] = parts[0] ** alpha
                    for p in parts[1:]:
                        cc.append(p)
                        w.append(p ** alpha)
                    n_refactors += 1
            pending.clear()

        traj.append(erosion(cc, cutoff))

    return traj, n_refactors
