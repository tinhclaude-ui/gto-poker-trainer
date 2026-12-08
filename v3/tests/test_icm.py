import numpy as np
import pytest

from gtotrainer.icm import bb_equivalent, icm_equity, parse_payouts
from gtotrainer.solver import range_percent, solve


def test_icm_basics():
    pay = (0.5, 0.3, 0.2)
    eq = icm_equity([10] * 8, pay)
    assert np.allclose(eq, 1 / 8)                       # equal stacks share equally
    eq = icm_equity([40, 25, 20, 15], pay)
    assert eq.sum() == pytest.approx(1.0)               # whole prize pool is paid out
    assert np.all(np.diff(eq) < 0)                      # bigger stack, more equity ...
    assert eq[0] / eq[-1] < 40 / 15                     # ... but less than proportionally
    # heads-up, 70/30: P(1st) = chip share
    assert icm_equity([3, 1], (0.7, 0.3)) == pytest.approx([0.75 * 0.7 + 0.25 * 0.3, 0.25 * 0.7 + 0.75 * 0.3])
    # a busted player takes the lowest place
    assert icm_equity([20, 0, 10], pay)[1] == pytest.approx(0.2)
    assert parse_payouts("50,30,20") == pytest.approx(pay)


def test_winner_take_all_is_chip_ev():
    stacks = np.array([25.0, 5.0, 10.0])
    assert bb_equivalent(stacks, (1.0,), 10.0) == pytest.approx(stacks - 10.0)
    chip = solve(4, 10.0, 0.0, 600, use_disk_cache=False)
    wta = solve(4, 10.0, 0.0, 600, use_disk_cache=False, payouts=(1.0,))
    for p in chip.subgames:
        assert np.allclose(chip.subgames[p].shove, wta.subgames[p].shove, atol=1e-6)
        assert np.allclose(chip.subgames[p].ev_shove, wta.subgames[p].ev_shove, atol=1e-6)


@pytest.fixture(scope="module")
def icm4():
    return solve(4, 10.0, 0.0, 2000, use_disk_cache=False, payouts=(0.5, 0.3, 0.2))


def test_icm_converges_and_tightens_calls(icm4):
    chip = solve(4, 10.0, 0.0, 2000, use_disk_cache=False)
    assert icm4.exploitability < 2e-3
    for p, sg in icm4.subgames.items():
        for q in sg.call:   # the risk premium: callers need more equity under ICM
            assert range_percent(sg.call[q]) < range_percent(chip.subgames[p].call[q])


def test_icm_best_response_property(icm4):
    for sg in icm4.subgames.values():
        best = np.maximum(sg.ev_shove, sg.ev_fold)
        assert np.all(best[sg.shove > 0.01] - sg.ev_shove[sg.shove > 0.01] < 0.02)
        assert np.all(best[sg.shove < 0.99] - sg.ev_fold < 0.02)


def test_scenario_find_spot():
    from gtotrainer.montecarlo import parse_range
    from gtotrainer.solver import TableConfig
    from gtotrainer.trainer import find_spot
    cfg = TableConfig(8, 10.0)
    rng = np.random.default_rng(0)
    combos = parse_range("A9o")
    for _ in range(5):
        hole, classes, rest, rec = find_spot(cfg, 7, rng, hand=combos, vs=6)
        assert tuple(sorted(hole[7])) in {tuple(sorted(c)) for c in combos}
        assert rec.opener == 6
        assert len({c for h in hole for c in h}) == 16      # no card dealt twice
        assert not set(int(x) for x in rest) & {c for h in hole for c in h}
