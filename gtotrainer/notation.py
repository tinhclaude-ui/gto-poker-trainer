"""Convert a strategy (probability per hand class) into standard range notation.

Example output: "22+, A2s+, K6s+, Q8s+, J8s+, T8s+, 97s+, 87s, A7o+, KTo+, QJo".
"X+" means every hand from X up to the top of its group; "A5s-A2s" a block;
hands played with probability >= `threshold` count as in the range.
"""
from __future__ import annotations

from .cards import CLASS_INDEX, RANKS


def _blocks(items):
    """Split a descending list of ints into contiguous runs."""
    runs, cur = [], []
    for x in items:
        if cur and x != cur[-1] - 1:
            runs.append(cur); cur = []
        cur.append(x)
    if cur:
        runs.append(cur)
    return runs


def to_notation(strategy, threshold: float = 0.5) -> str:
    inr = lambda name: strategy[CLASS_INDEX[name]] >= threshold
    parts = []
    pairs = [r for r in range(12, -1, -1) if inr(RANKS[r] * 2)]
    for run in _blocks(pairs):
        hi, lo = RANKS[run[0]] * 2, RANKS[run[-1]] * 2
        if run[0] == 12:
            parts.append(f"{lo}+")
        elif len(run) == 1:
            parts.append(hi)
        else:
            parts.append(f"{hi}-{lo}")
    for suit in ("s", "o"):
        for h in range(12, 0, -1):
            kick = [k for k in range(h - 1, -1, -1) if inr(RANKS[h] + RANKS[k] + suit)]
            for run in _blocks(kick):
                top, bot = RANKS[h] + RANKS[run[0]] + suit, RANKS[h] + RANKS[run[-1]] + suit
                if run[0] == h - 1 and len(run) > 1:
                    parts.append(f"{bot}+")
                elif len(run) == 1:
                    parts.append(top)
                else:
                    parts.append(f"{top}-{bot}")
    return ", ".join(parts) if parts else "(nothing)"
