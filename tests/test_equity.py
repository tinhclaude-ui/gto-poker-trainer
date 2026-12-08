import numpy as np

from gtotrainer.cards import CLASS_INDEX as C, CLASS_SIZE, blocker_matrix
from gtotrainer.equity import load_tables

# Well-known preflop all-in equities (ties counted half), e.g. from any equity calculator.
KNOWN = {("AA", "KK"): 0.82, ("AKs", "QQ"): 0.46, ("AKo", "22"): 0.47, ("72o", "AA"): 0.12,
         ("AA", "72o"): 0.88, ("JTs", "AKo"): 0.41, ("KK", "AKs"): 0.66}


def test_known_equities():
    E, _ = load_tables()
    for (a, b), eq in KNOWN.items():
        assert abs(E[C[a], C[b]] - eq) < 0.015, (a, b, E[C[a], C[b]])


def test_symmetry():
    E, _ = load_tables()
    assert np.allclose(E + E.T, 1.0, atol=1e-6)


def test_blocker_matrix():
    W = blocker_matrix()
    assert W.sum() == 1326 * 1225                # every ordered pair of disjoint combos
    assert W[C["AA"], C["AA"]] == 1 * 6          # 6 combos of AA, each leaves exactly 1 disjoint AA
    assert W[C["AKs"], C["AA"]] == 4 * 3         # each AKs blocks one ace: C(3,2) = 3 AA left
    assert np.allclose(W.sum(axis=1), CLASS_SIZE * 1225)
