"""Cards, combos and the 169 preflop hand classes.

Card encoding: an integer 0..51 = rank * 4 + suit, where rank 0..12 means 2..A
and suit 0..3 means c, d, h, s.

A *combo* is a specific pair of hole cards (e.g. As Kh). There are C(52,2) = 1326.
A *hand class* groups combos that are strategically identical before the flop
because suits only matter for "same suit or not": 13 pairs (6 combos each),
78 suited hands (4 combos each) and 78 offsuit hands (12 combos each),
13 + 78 + 78 = 169 classes, 13*6 + 78*4 + 78*12 = 1326 combos.
"""
from __future__ import annotations

from itertools import combinations

import numpy as np

RANKS = "23456789TJQKA"
SUITS = "cdhs"


def card_str(c: int) -> str:
    return RANKS[c // 4] + SUITS[c % 4]


def parse_card(s: str) -> int:
    return RANKS.index(s[0].upper()) * 4 + SUITS.index(s[1].lower())


def _build_classes():
    """Return list of class names in a fixed order, plus a 13x13 grid layout.

    Grid convention (the standard "hand chart"): row i / column j index ranks
    from A (0) down to 2 (12). Diagonal = pairs, upper-right = suited,
    lower-left = offsuit.
    """
    names = []
    grid = [[None] * 13 for _ in range(13)]
    order = list(range(12, -1, -1))  # A..2 as rank indices
    for i, ri in enumerate(order):
        for j, rj in enumerate(order):
            hi, lo = max(ri, rj), min(ri, rj)
            if i == j:
                name = RANKS[ri] * 2
            elif i < j:
                name = RANKS[hi] + RANKS[lo] + "s"
            else:
                name = RANKS[hi] + RANKS[lo] + "o"
            grid[i][j] = name
            names.append(name)
    return names, grid


CLASS_NAMES, GRID = _build_classes()
CLASS_INDEX = {n: i for i, n in enumerate(CLASS_NAMES)}
N_CLASSES = len(CLASS_NAMES)  # 169

ALL_COMBOS = list(combinations(range(52), 2))  # 1326 (low card, high card)
COMBO_INDEX = {c: i for i, c in enumerate(ALL_COMBOS)}


def combo_class(c1: int, c2: int) -> int:
    r1, r2 = c1 // 4, c2 // 4
    hi, lo = max(r1, r2), min(r1, r2)
    if r1 == r2:
        name = RANKS[hi] * 2
    elif c1 % 4 == c2 % 4:
        name = RANKS[hi] + RANKS[lo] + "s"
    else:
        name = RANKS[hi] + RANKS[lo] + "o"
    return CLASS_INDEX[name]


COMBO_CLASS = np.array([combo_class(a, b) for a, b in ALL_COMBOS], dtype=np.int16)
CLASS_COMBOS = [[k for k in range(len(ALL_COMBOS)) if COMBO_CLASS[k] == c] for c in range(N_CLASSES)]
CLASS_SIZE = np.array([len(x) for x in CLASS_COMBOS], dtype=np.float64)  # 6, 4 or 12


def combo_str(c1: int, c2: int) -> str:
    a, b = sorted((c1, c2), reverse=True)
    return card_str(a) + card_str(b)


def blocker_matrix() -> np.ndarray:
    """W[i, j] = number of (combo of class i, combo of class j) pairs that share no card.

    This is the exact joint weight of "player 1 holds class i and player 2 holds
    class j" (up to a constant), so it accounts for card removal / blockers.
    """
    cards = np.array(ALL_COMBOS)
    a = cards[:, 0][:, None]
    b = cards[:, 1][:, None]
    conflict = (a == cards[:, 0][None, :]) | (a == cards[:, 1][None, :]) | (b == cards[:, 0][None, :]) | (b == cards[:, 1][None, :])
    ok = (~conflict).astype(np.float64)  # 1326 x 1326
    onehot = np.zeros((len(ALL_COMBOS), N_CLASSES))
    onehot[np.arange(len(ALL_COMBOS)), COMBO_CLASS] = 1.0
    return onehot.T @ ok @ onehot
