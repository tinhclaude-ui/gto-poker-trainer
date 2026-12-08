"""Player strategies used by the table simulator and trainer.

A strategy answers two questions, each as a probability:
  open_prob(cfg, pos, cls)            folded to `pos`; P(shove) holding class `cls`
  call_prob(cfg, opener, pos, cls)    `opener` shoved, folded to `pos`; P(call)

`GTOStrategy` reads the CFR+ solution. The other profiles are deliberately
leaky opponents that model common human mistakes, ranked by "equity vs a
random hand" so their ranges at least contain sensible hands.
"""
from __future__ import annotations

import numpy as np

from .cards import CLASS_SIZE
from .equity import load_tables
from .solver import TableConfig, solve


def strength_order() -> np.ndarray:
    """Each class's percentile rank (0 = best) by all-in equity vs a random hand."""
    E, W = load_tables()
    eq_vs_random = (W * E).sum(axis=1) / W.sum(axis=1)
    order = np.argsort(-eq_vs_random)
    cum = np.cumsum(CLASS_SIZE[order]) / CLASS_SIZE.sum()
    pct = np.empty_like(cum)
    pct[order] = cum - CLASS_SIZE[order] / CLASS_SIZE.sum()  # share of combos strictly better
    return pct


class Strategy:
    name = "base"

    def open_prob(self, cfg: TableConfig, pos: int, cls: int) -> float:
        raise NotImplementedError

    def call_prob(self, cfg: TableConfig, opener: int, pos: int, cls: int) -> float:
        raise NotImplementedError


class GTOStrategy(Strategy):
    name = "GTO"

    def open_prob(self, cfg, pos, cls):
        return float(solve(cfg.players, cfg.stack, cfg.ante, bunching=cfg.bunching, payouts=cfg.payouts, stacks=cfg.stacks).subgames[pos].shove[cls])

    def call_prob(self, cfg, opener, pos, cls):
        return float(solve(cfg.players, cfg.stack, cfg.ante, bunching=cfg.bunching, payouts=cfg.payouts, stacks=cfg.stacks).subgames[opener].call[pos][cls])


class TopPercentStrategy(Strategy):
    """Shove the top `open_pct` of hands from any seat, call with the top `call_pct`."""

    def __init__(self, name: str, open_pct: float, call_pct: float):
        self.name, self.open_pct, self.call_pct = name, open_pct, call_pct
        self._pct = strength_order()

    def open_prob(self, cfg, pos, cls):
        return float(self._pct[cls] < self.open_pct)

    def call_prob(self, cfg, opener, pos, cls):
        return float(self._pct[cls] < self.call_pct)


class GTOWithCallingLeak(Strategy):
    """Opens like GTO but calls with a fixed top-percent range."""

    def __init__(self, name: str, call_pct: float):
        self.name, self.call_pct = name, call_pct
        self._gto = GTOStrategy()
        self._pct = strength_order()

    def open_prob(self, cfg, pos, cls):
        return self._gto.open_prob(cfg, pos, cls)

    def call_prob(self, cfg, opener, pos, cls):
        return float(self._pct[cls] < self.call_pct)


class RandomStrategy(Strategy):
    name = "Random"

    def open_prob(self, cfg, pos, cls):
        return 0.5

    def call_prob(self, cfg, opener, pos, cls):
        return 0.5


def profiles() -> dict[str, Strategy]:
    return {
        "gto": GTOStrategy(),
        "nit": TopPercentStrategy("Nit (shoves top 8%, calls top 5%)", 0.08, 0.05),
        "maniac": TopPercentStrategy("Maniac (shoves top 45%, calls top 30%)", 0.45, 0.30),
        "station": GTOWithCallingLeak("Calling station (GTO shoves, calls top 45%)", 0.45),
        "scared": GTOWithCallingLeak("Scared caller (GTO shoves, calls top 4%)", 0.04),
        "random": RandomStrategy(),
    }
