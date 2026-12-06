import numpy as np
import pytest

from gtotrainer.cards import CLASS_INDEX as C
from gtotrainer.solver import range_percent, solve


@pytest.fixture(scope="module")
def hu10():
    return solve(2, 10.0, 0.0, 2000, use_disk_cache=False)


@pytest.fixture(scope="module")
def max8():
    return solve(8, 10.0, 0.0, 2000, use_disk_cache=False)


def test_converges_to_equilibrium(hu10, max8):
    # exploitability in bb per hand; 0.001 bb = 1 milli-big-blind
    assert hu10.exploitability < 1e-3
    assert max8.exploitability < 1e-3


def test_heads_up_matches_published_ranges(hu10):
    # Published heads-up push/fold Nash at 10 bb (no ante): SB shoves ~58%, BB calls ~37%.
    sg = hu10.subgames[0]
    assert 55 < range_percent(sg.shove) < 61
    assert 34 < range_percent(sg.call[1]) < 40


def test_best_response_property(max8):
    # At equilibrium every pure action played with frequency > 0 must be (near) EV-maximising.
    for p, sg in max8.subgames.items():
        best = np.maximum(sg.ev_shove, sg.ev_fold)
        played = sg.shove > 0.01
        assert np.all(best[played] - sg.ev_shove[played] < 0.02)
        assert np.all(best[sg.shove < 0.99] - sg.ev_fold < 0.02)


def test_sanity_of_ranges(max8):
    pos = max8.config.positions
    shove = [range_percent(max8.subgames[p].shove) for p in range(7)]
    assert shove == sorted(shove)                     # later positions shove wider
    assert max8.subgames[0].shove[C["AA"]] == pytest.approx(1)
    assert max8.subgames[0].shove[C["72o"]] == pytest.approx(0)
    assert max8.subgames[pos.index("SB")].call[7][C["AA"]] == pytest.approx(1)


def test_ev_bounds(max8):
    for sg in max8.subgames.values():
        assert np.all(sg.ev_shove <= 1.5 + 1e-9 + 10)  # can't win more than the pot
        assert np.all(sg.ev_shove >= -10 - 1e-9)


def test_cfr_plus_beats_vanilla_cfr():
    from gtotrainer.equity import load_tables
    from gtotrainer.solver import SubgameSolver, TableConfig
    E, W = load_tables()
    cfg = TableConfig(8, 10.0)
    plus = SubgameSolver(cfg, 5, E, W).solve(300, "cfr+", [10, 300]).trace
    vanilla = SubgameSolver(cfg, 5, E, W).solve(300, "cfr", [10, 300]).trace
    assert plus[-1][1] < plus[0][1]          # converging
    assert plus[-1][1] < vanilla[-1][1] / 10  # and much faster than vanilla CFR
