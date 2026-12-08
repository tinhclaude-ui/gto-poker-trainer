import numpy as np

from gtotrainer.solver import TableConfig
from gtotrainer.strategies import profiles
from gtotrainer.table import simulate


def test_chips_are_conserved():
    prof = profiles()
    cfg = TableConfig(8, 10.0)
    r = simulate(cfg, [prof[k] for k in ["gto", "nit", "maniac", "station", "scared", "random", "gto", "gto"]], 800, 1)
    assert abs(r.mean.sum()) < 1e-9
    assert abs(r.mean_ev.sum()) < 1e-9


def test_deviating_from_gto_loses():
    # Nash equilibrium: a single deviator cannot gain. A random player loses heavily.
    prof = profiles()
    cfg = TableConfig(8, 10.0)
    r = simulate(cfg, [prof["random"]] + [prof["gto"]] * 7, 8000, 2)
    ci = 1.96 * r.sd_ev[0] / np.sqrt(r.hands)
    assert r.mean_ev[0] + ci < 0
