"""Independent Chip Model (ICM): turning tournament chip stacks into prize money.

In a cash game a chip is worth the same amount whether you have 5 bb or 50 bb,
so maximising chip EV (cEV) is the right goal. In a tournament with a payout
table it is not: chips you win add less prize money than chips you lose take
away, because a player who busts gets nothing more while the survivors move up
the pay ladder. The Independent Chip Model, due to Malmuth (1987) and Harville
(1973), estimates each player's share of the prize pool from the stacks alone:

    P(player k finishes 1st) = s_k / sum(s)

and, given who finished in the places above, the next place is filled the same
way from the players who remain. A player's equity ($EV) is the sum over places
of P(finish in that place) x payout for that place. This is the
Malmuth-Harville model. Diaconis & Ethier (2022) compare it with exact
gambler's-ruin finishing probabilities; Gilbert (2009) shows the risk aversion
it implies. Full references are in docs/ICM.md.

Units used by the solver
------------------------
To keep every number in the trainer in big blinds, $EV is reported as
"bb-equivalent": a share of the prize pool times the total chips in play,
minus the starting stack. With a winner-take-all payout, ICM equity equals the
chip share, so bb-equivalents are exactly chip EV; flatter payouts make busting
more costly than doubling up is valuable ("risk premium").
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np


def parse_payouts(text: str) -> tuple[float, ...]:
    """'50,30,20' -> (0.5, 0.3, 0.2). Values are normalised to sum to 1."""
    vals = [float(x) for x in text.replace("/", ",").split(",") if x.strip()]
    if not vals or any(v < 0 for v in vals) or sum(vals) <= 0:
        raise ValueError(f"bad payout table: {text!r}")
    tot = sum(vals)
    return tuple(v / tot for v in vals)


def icm_equity(stacks, payouts) -> np.ndarray:
    """Malmuth-Harville ICM: each player's expected share of the prize pool.

    stacks: chip counts (0 = busted). Busted players finish below every survivor
    and share the places left over equally (they are tied for those places).
    payouts: fraction of the prize pool for 1st, 2nd, ... (need not sum to 1).
    """
    stacks = tuple(float(s) for s in stacks)
    payouts = tuple(float(p) for p in payouts)
    n = len(stacks)
    alive = tuple(i for i in range(n) if stacks[i] > 0)
    eq = np.zeros(n)
    m = len(alive)
    pay = list(payouts[:n]) + [0.0] * max(0, n - len(payouts))
    dead = [i for i in range(n) if stacks[i] <= 0]
    if dead:  # places m+1..n, shared equally by the busted players
        share = sum(pay[m:n]) / len(dead)
        for i in dead:
            eq[i] = share
    eq_alive = _mh(tuple(stacks[i] for i in alive), tuple(pay[:m]))
    for k, i in enumerate(alive):
        eq[i] = eq_alive[k]
    return eq


@lru_cache(maxsize=4096)
def _mh(stacks: tuple, pay: tuple) -> tuple:
    n = len(stacks)
    if n == 0 or not any(pay):
        return (0.0,) * n
    total = sum(stacks)
    out = [0.0] * n
    for k in range(n):
        p_first = stacks[k] / total
        out[k] += p_first * pay[0]
        rest = stacks[:k] + stacks[k + 1:]
        sub = _mh(rest, pay[1:])
        for j, v in enumerate(sub):
            out[j if j < k else j + 1] += p_first * v
    return tuple(out)


def bb_equivalent(stacks, payouts, start_stack: float) -> np.ndarray:
    """ICM equity as bb-equivalents: share x total chips - starting stack."""
    stacks = np.asarray(stacks, dtype=float)
    return icm_equity(stacks, payouts) / sum(payouts) * stacks.sum() - start_stack
