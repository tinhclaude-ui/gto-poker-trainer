"""Deal and play push/fold hands at an N-handed table, and run long simulations.

Realised results include luck (which board comes). Simulations therefore also
report *all-in-adjusted* results, which replace each showdown's actual outcome
by its expected value (equity x pot). Both have the same mean, but the adjusted
version has far smaller variance, so it needs far fewer hands to tell whether
one strategy beats another.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .cards import COMBO_CLASS, COMBO_INDEX, combo_str, card_str
from .equity import load_tables
from .evaluator import evaluate
from .solver import TableConfig
from .strategies import Strategy


@dataclass
class HandRecord:
    hole: list                      # per position: (c1, c2)
    classes: list                   # per position: class index
    actions: list = field(default_factory=list)   # (position, "shove"|"fold"|"call")
    opener: int | None = None
    caller: int | None = None
    board: list | None = None
    net: np.ndarray | None = None   # realised chips per position (bb)
    net_ev: np.ndarray | None = None  # all-in-adjusted chips per position (bb)
    winner: str = ""

    def describe(self, cfg: TableConfig) -> str:
        pos = cfg.positions
        parts = [f"{pos[p]} {a}s" for p, a in self.actions if a != "fold"]
        folds = sum(1 for _, a in self.actions if a == "fold")
        s = ", ".join(parts) if parts else "everyone folds"
        if self.board:
            s += " | board " + " ".join(card_str(c) for c in self.board)
        return s + (f" ({folds} folds)" if folds else "")


def deal(n_players: int, rng: np.random.Generator):
    deck = rng.permutation(52)
    hole = [tuple(sorted((int(deck[2 * k]), int(deck[2 * k + 1])))) for k in range(n_players)]
    classes = [int(COMBO_CLASS[COMBO_INDEX[h]]) for h in hole]
    rest = deck[2 * n_players:]
    return hole, classes, rest


def act(cfg: TableConfig, strategies, hole, classes, rng, start=0, rec: HandRecord | None = None,
        stop_at: int | None = None):
    """Run the push/fold action from seat `start`. If stop_at is given, stop before that seat acts.

    Returns the HandRecord with opener/caller filled in (as far as the action got).
    """
    rec = rec or HandRecord(hole, classes)
    for p in range(start, cfg.players):
        if p == stop_at:
            return rec
        if rec.caller is not None:
            rec.actions.append((p, "fold"))
            continue
        if rec.opener is None:
            if p == cfg.players - 1:  # folded to the BB: it wins without acting
                break
            pr = strategies[p].open_prob(cfg, p, classes[p])
            if rng.random() < pr:
                rec.opener = p; rec.actions.append((p, "shove"))
            else:
                rec.actions.append((p, "fold"))
        else:
            pr = strategies[p].call_prob(cfg, rec.opener, p, classes[p])
            if rng.random() < pr:
                rec.caller = p; rec.actions.append((p, "call"))
            else:
                rec.actions.append((p, "fold"))
    return rec


def settle(cfg: TableConfig, rec: HandRecord, rest: np.ndarray, score_fn=None):
    """Fill in board, realised and all-in-adjusted results (bb) for each position.

    Results are net chips (or, with a payout table, ICM bb-equivalents) of the final stacks.
    An all-in is played for the effective stack, the smaller of the two players' stacks.
    """
    if rec.opener is None or rec.caller is None:
        winner = cfg.players - 1 if rec.opener is None else rec.opener
        rec.net = cfg.utility(cfg.foldall_stacks(winner))
        rec.net_ev = rec.net.copy()
        rec.winner = cfg.positions[winner]
        return rec
    o, c = rec.opener, rec.caller
    board = [int(x) for x in rest[:5]]
    rec.board = board
    so = evaluate(np.array([list(rec.hole[o]) + board]))[0]
    sc = evaluate(np.array([list(rec.hole[c]) + board]))[0]
    share_o = 1.0 if so > sc else (0.0 if so < sc else 0.5)
    u_win = cfg.utility(cfg.showdown_stacks(o, c, True))
    u_lose = cfg.utility(cfg.showdown_stacks(o, c, False))
    if share_o == 0.5:  # split pot: each gets half
        rec.net = cfg.utility((cfg.showdown_stacks(o, c, True) + cfg.showdown_stacks(o, c, False)) / 2)
    else:
        rec.net = u_win if share_o == 1 else u_lose
    rec.winner = cfg.positions[o] if share_o == 1 else (cfg.positions[c] if share_o == 0 else "split")
    E, _ = load_tables()
    eq = E[rec.classes[o], rec.classes[c]]
    rec.net_ev = eq * u_win + (1 - eq) * u_lose
    return rec


def play_hand(cfg: TableConfig, strategies, rng) -> HandRecord:
    hole, classes, rest = deal(cfg.players, rng)
    rec = act(cfg, strategies, hole, classes, rng)
    return settle(cfg, rec, rest)


@dataclass
class SimResult:
    names: list
    hands: int
    mean: np.ndarray        # bb/hand realised, per player
    sd: np.ndarray
    mean_ev: np.ndarray     # bb/hand all-in adjusted
    sd_ev: np.ndarray

    def table(self) -> str:
        lines = [f"{'Player':48s} {'bb/100':>9s} {'±95% CI':>9s} {'EV bb/100':>10s} {'±95% CI':>9s}"]
        for k, n in enumerate(self.names):
            ci = 1.96 * self.sd[k] / np.sqrt(self.hands) * 100
            ci_ev = 1.96 * self.sd_ev[k] / np.sqrt(self.hands) * 100
            lines.append(f"{n:48s} {100*self.mean[k]:9.2f} {ci:9.2f} {100*self.mean_ev[k]:10.2f} {ci_ev:9.2f}")
        return "\n".join(lines)


def simulate(cfg: TableConfig, players: list[Strategy], hands: int, seed: int = 0) -> SimResult:
    res, res_ev = simulate_detailed(cfg, players, hands, seed)
    return SimResult([p.name for p in players], len(res), res.mean(0), res.std(0, ddof=1),
                     res_ev.mean(0), res_ev.std(0, ddof=1))


def simulate_detailed(cfg: TableConfig, players: list[Strategy], hands: int, seed: int = 0):
    """Per-hand results: arrays (hands, players) of realised and all-in-adjusted chips.

    Seat `players` (one strategy per seat) and play `hands` hands, rotating the button.

    Every player plays every position equally often (hands is rounded up to a
    multiple of the table size), so results do not depend on seat luck.
    """
    rng = np.random.default_rng(seed)
    n = cfg.players
    rounds = -(-hands // n)
    total = rounds * n
    res = np.zeros((total, n)); res_ev = np.zeros((total, n))
    for h in range(total):
        shift = h % n
        # player k sits in position (k + shift) % n
        seat_of_pos = [(pos - shift) % n for pos in range(n)]
        strategies = [players[seat_of_pos[pos]] for pos in range(n)]
        rec = play_hand(cfg, strategies, rng)
        for pos in range(n):
            res[h, seat_of_pos[pos]] = rec.net[pos]
            res_ev[h, seat_of_pos[pos]] = rec.net_ev[pos]
    return res, res_ev
