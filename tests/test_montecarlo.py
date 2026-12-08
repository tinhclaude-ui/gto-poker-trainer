import numpy as np
import pytest

from gtotrainer.montecarlo import equity, parse_range, sessions
from gtotrainer.solver import TableConfig
from gtotrainer.strategies import profiles


def test_parse_range_counts():
    assert len(parse_range("AA")) == 6
    assert len(parse_range("AKs")) == 4 and len(parse_range("AKo")) == 12 and len(parse_range("AK")) == 16
    assert len(parse_range("QQ+")) == 18
    assert len(parse_range("77-55")) == 18
    assert len(parse_range("AJs+")) == 12            # AJs AQs AKs
    assert len(parse_range("A5s-A2s")) == 16
    assert len(parse_range("any")) == 1326
    assert parse_range("AhKh") == [(11 * 4 + 2, 12 * 4 + 2)]  # Kh, Ah (rank*4 + suit, h = 2)
    with pytest.raises(ValueError):
        parse_range("AX")


def test_exact_matches_known_value():
    # AhKh vs QsQd preflop, exact enumeration of all 1,712,304 boards: 46.2% / 53.8%.
    r = equity(["AhKh", "QsQd"])
    assert r.exact and r.samples == 1_712_304
    assert abs(r.equity[0] - 0.462) < 0.002
    assert abs(r.equity.sum() - 1) < 1e-9


def test_monte_carlo_agrees_with_exact_within_error():
    exact = equity(["AsKd", "7c7d", "Th9h"], board="Kh")
    assert exact.exact
    # Force Monte Carlo by turning off enumeration
    mc = equity(["AsKd", "7c7d", "Th9h"], board="Kh", samples=60_000, exact_limit=0)
    assert not mc.exact
    assert np.all(np.abs(mc.equity - exact.equity) < 4 * mc.stderr + 1e-3)


def test_range_vs_range_symmetry():
    r = equity(["QQ", "QQ"], samples=20_000)
    assert abs(r.equity[0] - 0.5) < 0.01


def test_sessions_shape_and_centre():
    p = profiles()
    rep = sessions(TableConfig(8, 10.0), p["gto"], p["station"], session_hands=400, n_sessions=1500,
                   base_hands=8000, seed=3)
    assert rep.finals.shape == (1500,)
    assert np.all(rep.drawdowns >= 0)
    # bootstrap mean is centred on the win rate (within sampling error)
    se = rep.finals.std() / np.sqrt(len(rep.finals))
    assert abs(rep.finals.mean() - rep.winrate * 400) < 4 * se
    assert "Sessions that lose" in rep.text()


def test_verify_agrees_heads_up():
    # Heads-up there are no folded players, so simulation and solver must agree within error.
    from gtotrainer.montecarlo import verify_spot
    r = verify_spot(TableConfig(2, 10.0), "SB", "K5s", None, samples=6000, seed=2)
    assert abs(r.mc_ev - r.solver_ev) < 4 * r.mc_se + 0.01


def test_bunching_weights():
    from gtotrainer.cards import CLASS_INDEX as C
    from gtotrainer.montecarlo import estimate_bunching
    from gtotrainer.solver import solve
    sol = solve(8, 10.0, 0.0)
    b = estimate_bunching(sol.config, sol, samples=300_000, seed=1)
    assert np.allclose(b[0][0], 1.0, atol=0.08)          # nobody folded before UTG: no bunching
    assert b[6][6][C["AA"]] > 1.15                       # after six folds the SB holds aces more often
    assert b[6][6][C["72o"]] < 1.0


def test_bunching_is_identity_heads_up():
    from gtotrainer.solver import range_percent, solve
    plain = solve(2, 10.0, 0.0, 1000, use_disk_cache=False)
    bunch = solve(2, 10.0, 0.0, 1000, use_disk_cache=False, bunching=True)
    assert abs(range_percent(plain.subgames[0].shove) - range_percent(bunch.subgames[0].shove)) < 0.5
