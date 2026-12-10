import numpy as np
import pytest

from gtotrainer.solver import TableConfig, range_percent, solve


def test_equal_stacks_collapse_to_plain_game():
    a = solve(4, 10.0, 0.0, 600, use_disk_cache=False)
    b = solve(4, 10.0, 0.0, 600, use_disk_cache=False, stacks=(10, 10, 10, 10))
    assert b.config.stacks == ()
    for p in a.subgames:
        assert np.allclose(a.subgames[p].shove, b.subgames[p].shove)


def test_effective_stack_payoffs():
    cfg = TableConfig(4, stacks=(20.0, 10.0, 10.0, 5.0))
    assert cfg.effective(0, 3) == 5.0
    win = cfg.showdown_stacks(0, 3, True)      # UTG (20) beats BB (5): BB's 5 + SB's 0.5
    assert win[0] == pytest.approx(25.5) and win[3] == 0.0
    lose = cfg.showdown_stacks(0, 3, False)    # UTG keeps the 15 bb the BB can't cover
    assert lose[0] == pytest.approx(15.0) and lose[3] == pytest.approx(10.5)
    for st in (win, lose):                     # chips are conserved
        assert st.sum() == pytest.approx(sum(cfg.stacks))
    assert cfg.utility(win).sum() == pytest.approx(0.0)


def test_short_big_blind_calls_wider():
    even = solve(4, 10.0, 0.0, 2000, use_disk_cache=False)
    short = solve(4, 10.0, 0.0, 2000, use_disk_cache=False, stacks=(10, 10, 10, 4))
    assert short.exploitability < 1e-3
    sb = 2  # SB opener, BB caller: a 4 bb BB is getting a better price, so it calls wider ...
    assert range_percent(short.subgames[sb].call[3]) > range_percent(even.subgames[sb].call[3]) + 10
    # ... and the SB, risking less when called, shoves wider
    assert range_percent(short.subgames[sb].shove) > range_percent(even.subgames[sb].shove)


def test_bad_stacks_rejected():
    with pytest.raises(ValueError):
        solve(4, 10.0, 0.0, 10, use_disk_cache=False, stacks=(10, 10))
