"""Preflop all-in equity between the 169 hand classes.

E[i, j] = probability that class i beats class j when both are all-in before
the flop and all five board cards are dealt, counting a tie as half a win.

It is estimated by Monte Carlo: for each pair of classes we draw random
non-overlapping concrete combos (so card removal is respected) and random
boards from the remaining 48 cards. With the default 100,000 samples per pair
the standard error of each entry is at most about 0.16 percentage points.
Exact symmetries are enforced: E[i, i] = 0.5 and E[j, i] = 1 - E[i, j].

The table ships precomputed in gtotrainer/data/equity_169.npz; rebuild it with
`python -m gtotrainer build-equity`.
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

from .cards import ALL_COMBOS, CLASS_COMBOS, N_CLASSES, blocker_matrix
from .evaluator import evaluate

DATA_DIR = Path(__file__).parent / "data"
EQUITY_FILE = DATA_DIR / "equity_169.npz"
_COMBO_CARDS = np.array(ALL_COMBOS, dtype=np.int64)


def sample_matchups(ci: int, cj: int, n: int, rng: np.random.Generator):
    """Draw n random (combo of class ci, combo of class cj) pairs sharing no card."""
    a_out, b_out, got = [], [], 0
    ca, cb = np.array(CLASS_COMBOS[ci]), np.array(CLASS_COMBOS[cj])
    while got < n:
        m = 2 * (n - got) + 64
        a = _COMBO_CARDS[rng.choice(ca, m)]
        b = _COMBO_CARDS[rng.choice(cb, m)]
        ok = (a[:, :, None] != b[:, None, :]).all(axis=(1, 2))
        a_out.append(a[ok]); b_out.append(b[ok]); got += int(ok.sum())
    return np.concatenate(a_out)[:n], np.concatenate(b_out)[:n]


def sample_boards(dead: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """For each row of dead cards (n, k) draw 5 distinct board cards not in it."""
    n = dead.shape[0]
    keys = rng.random((n, 52))
    keys[np.arange(n)[:, None], dead] = 2.0  # push dead cards to the end
    return np.argpartition(keys, 5, axis=1)[:, :5]


def showdown(hand_a: np.ndarray, hand_b: np.ndarray, board: np.ndarray) -> np.ndarray:
    """Return 1 where a wins, 0 where b wins, 0.5 for a split pot."""
    sa = evaluate(np.concatenate([hand_a, board], axis=1))
    sb = evaluate(np.concatenate([hand_b, board], axis=1))
    return np.where(sa > sb, 1.0, np.where(sa < sb, 0.0, 0.5))


def matchup_equity(ci: int, cj: int, n: int, seed: int) -> float:
    rng = np.random.default_rng(seed)
    a, b = sample_matchups(ci, cj, n, rng)
    board = sample_boards(np.concatenate([a, b], axis=1), rng)
    return float(showdown(a, b, board).mean())


def _work(args):
    pairs, n, seed = args
    return [(i, j, matchup_equity(i, j, n, seed * 100_003 + i * 211 + j)) for i, j in pairs]


def build_equity_table(samples: int = 100_000, seed: int = 1, workers: int | None = None, progress=True) -> np.ndarray:
    pairs = [(i, j) for i in range(N_CLASSES) for j in range(i + 1, N_CLASSES)]
    chunks = [pairs[k:k + 200] for k in range(0, len(pairs), 200)]
    E = np.full((N_CLASSES, N_CLASSES), 0.5)
    workers = workers or os.cpu_count() or 1
    with ProcessPoolExecutor(workers) as ex:
        for done, res in enumerate(ex.map(_work, [(c, samples, seed) for c in chunks]), 1):
            for i, j, e in res:
                E[i, j], E[j, i] = e, 1.0 - e
            if progress:
                print(f"\r  equity table: {done}/{len(chunks)} chunks", end="", flush=True)
    if progress:
        print()
    return E


def save_equity_table(E: np.ndarray, samples: int, path: Path = EQUITY_FILE):
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, equity=E.astype(np.float32), samples=samples, weights=blocker_matrix())


@lru_cache(maxsize=1)
def load_tables(path: str = str(EQUITY_FILE)):
    """Return (E, W): equity matrix and blocker-aware combo-pair weight matrix."""
    if not Path(path).exists():
        raise FileNotFoundError(f"{path} missing - run `python -m gtotrainer build-equity` first")
    d = np.load(path)
    return d["equity"].astype(np.float64), d["weights"].astype(np.float64)
