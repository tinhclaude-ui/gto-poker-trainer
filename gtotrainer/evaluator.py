"""Vectorised 7-card poker hand evaluator (numpy only).

`evaluate(cards)` takes an (N, 7) int array of cards (see cards.py encoding) and
returns an (N,) int array of scores where a higher score is a better hand and
equal scores tie. Score layout: category << 20 | r1 << 16 | ... | r5, where
category is 0 high card, 1 pair, 2 two pair, 3 trips, 4 straight, 5 flush,
6 full house, 7 quads, 8 straight flush, and r1..r5 are tie-break ranks (0..12).

Ranks are held as 13-bit masks; a 2^14 lookup table gives the highest set bit.
"""
from __future__ import annotations

import numpy as np

HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, QUADS, STRAIGHT_FLUSH = range(9)
CATEGORY_NAMES = ["High card", "Pair", "Two pair", "Three of a kind", "Straight", "Flush",
                  "Full house", "Four of a kind", "Straight flush"]

# HIGHBIT[m] = index of highest set bit of m (or -1 for m == 0)
HIGHBIT = np.full(1 << 14, -1, dtype=np.int64)
for _m in range(1, 1 << 14):
    HIGHBIT[_m] = _m.bit_length() - 1

_BITS = (1 << np.arange(13)).astype(np.int64)


def _topk(mask: np.ndarray, k: int):
    """Return k arrays with the k highest set ranks of each mask (0 if missing)."""
    out = []
    m = mask.copy()
    for _ in range(k):
        h = HIGHBIT[m]
        out.append(np.maximum(h, 0))
        m = np.where(h >= 0, m & ~(np.int64(1) << np.maximum(h, 0)), m)
    return out


def _straight_high(mask: np.ndarray) -> np.ndarray:
    """Highest straight top-card rank in a 13-bit rank mask, or -1 if none.

    The ace is copied below the deuce so A-2-3-4-5 (the "wheel") counts,
    with the five as its top card.
    """
    m = (mask << 1) | ((mask >> 12) & 1)  # bit 0 = ace-low, bit r+1 = rank r
    s = m & (m >> 1) & (m >> 2) & (m >> 3) & (m >> 4)
    h = HIGHBIT[s]
    return np.where(h >= 0, h + 3, -1)  # bit b of s means ranks b-1..b+3 → top rank b+3


def _pack(cat, r):
    score = np.asarray(cat, dtype=np.int64) << 20
    for i, x in enumerate(r):
        score = score | (np.asarray(x, dtype=np.int64) << (16 - 4 * i))
    return score


def evaluate(cards: np.ndarray) -> np.ndarray:
    cards = np.asarray(cards, dtype=np.int64)
    n = cards.shape[0]
    ranks = cards // 4
    suits = cards % 4

    counts = (ranks[:, :, None] == np.arange(13)[None, None, :]).sum(axis=1)
    present = (counts > 0).astype(np.int64) @ _BITS
    pairs_plus = (counts >= 2).astype(np.int64) @ _BITS
    trips_plus = (counts >= 3).astype(np.int64) @ _BITS
    quads = (counts == 4).astype(np.int64) @ _BITS

    # Cards are distinct, so summing rank bits per suit equals OR-ing them.
    is_suit = suits[:, :, None] == np.arange(4)[None, None, :]  # (n, 7, 4)
    suit_masks = (is_suit * (np.int64(1) << ranks)[:, :, None]).sum(axis=1)
    suit_counts = is_suit.sum(axis=1)
    flush_suit = np.argmax(suit_counts, axis=1)
    has_flush = suit_counts[np.arange(n), flush_suit] >= 5
    flush_mask = np.where(has_flush, suit_masks[np.arange(n), flush_suit], 0)

    score = np.zeros(n, dtype=np.int64)
    done = np.zeros(n, dtype=bool)

    def assign(cond, value):
        nonlocal score, done
        sel = cond & ~done
        score = np.where(sel, value, score)
        done = done | sel

    # Straight flush
    sf = _straight_high(flush_mask)
    assign(sf >= 0, _pack(STRAIGHT_FLUSH, [sf]))
    # Quads: quad rank + best other card
    q = HIGHBIT[quads]
    qk = HIGHBIT[present & ~(np.int64(1) << np.maximum(q, 0))]
    assign(q >= 0, _pack(QUADS, [q, qk]))
    # Full house: best trips + best other pair-or-better
    t = HIGHBIT[trips_plus]
    fh_pair = HIGHBIT[pairs_plus & ~(np.int64(1) << np.maximum(t, 0))]
    assign((t >= 0) & (fh_pair >= 0), _pack(FULL_HOUSE, [t, fh_pair]))
    # Flush: top five cards of the flush suit
    assign(has_flush, _pack(FLUSH, _topk(flush_mask, 5)))
    # Straight
    st = _straight_high(present)
    assign(st >= 0, _pack(STRAIGHT, [st]))
    # Trips + two kickers
    tk = _topk(present & ~(np.int64(1) << np.maximum(t, 0)), 2)
    assign(t >= 0, _pack(TRIPS, [t] + tk))
    # Two pair: top two pairs + best remaining card
    p1, p2 = _topk(pairs_plus, 2)
    two = (pairs_plus & (pairs_plus - 1)) != 0  # at least two bits set
    rest = present & ~(np.int64(1) << p1) & ~(np.int64(1) << p2)
    assign(two, _pack(TWO_PAIR, [p1, p2, HIGHBIT[rest]]))
    # One pair + three kickers
    p = HIGHBIT[pairs_plus]
    pk = _topk(present & ~(np.int64(1) << np.maximum(p, 0)), 3)
    assign(p >= 0, _pack(PAIR, [p] + pk))
    # High card
    assign(np.ones(n, dtype=bool), _pack(HIGH_CARD, _topk(present, 5)))
    return score


def category(score: np.ndarray) -> np.ndarray:
    return np.asarray(score) >> 20
