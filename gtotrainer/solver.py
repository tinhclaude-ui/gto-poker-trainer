"""Push/fold equilibrium solver for an N-handed No-Limit Hold'em table (CFR+).

The game
--------
Every player starts the hand with the same stack of S big blinds (bb). Each
player posts an ante `a` (optional), the small blind posts 0.5 bb and the big
blind 1 bb; those posts count as part of S. Players act in order
(UTG ... BTN, SB, BB). The first player to act voluntarily either folds or
moves all-in ("shoves"). Once someone has shoved, every player behind can only
call all-in or fold. If everyone folds the shover wins the blinds and antes.

Modelling assumptions (stated in docs/ALGORITHM.md as well):
1. No overcalls: once one player calls the shove the pot is heads-up and the
   rest fold. Real equilibria overcall with a few premium hands; those spots
   are rare at these stack depths and would need three-way equities.
2. Cards held by players who folded earlier are not removed from the deck
   when computing later players' hand distributions ("folded-card removal").
   Card removal *between the two players who go all-in* is modelled exactly.
3. Payoffs are in chips (chip EV, "cEV") by default. With a payout table
   (`payouts`) they are tournament money under the Independent Chip Model
   (ICM, see icm.py), reported in bb-equivalents.

Because of (1) and (2) the game splits into sub-games, one per opening
position: "folded to position p, p shoves or folds, then players p+1..BB call
or fold in turn". Heads-up push/fold is the sub-game p = SB. In chip EV the
sub-games are independent. Under ICM a player who folds still cares how the
rest of the hand goes (someone else busting moves them up the pay ladder), so
the sub-games are solved backwards from the SB, and each one uses the value of
the next one as the value of folding.

The algorithm
-------------
Counterfactual Regret Minimisation (Zinkevich et al. 2007) with the CFR+
modifications (Tammelin 2014; Tammelin et al. 2015): regrets are floored at
zero after every update (regret-matching+), players update alternately, and
the reported average strategy weights iteration t by t (linear averaging).
Each player's decision is one information set per hand class (169 of them),
so a whole layer of decisions is updated with a few 169x169 matrix products.

Convergence is measured with exploitability: for each player, how much EV
(bb per hand) they could gain by switching to a best response while the
others keep the computed strategy. At an exact Nash equilibrium it is 0.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import pickle
from functools import lru_cache
from pathlib import Path

import numpy as np

from .cards import CLASS_NAMES, CLASS_SIZE, N_CLASSES
from .equity import load_tables

POSITION_NAMES = {
    2: ["SB", "BB"],
    3: ["BTN", "SB", "BB"],
    4: ["CO", "BTN", "SB", "BB"],
    5: ["HJ", "CO", "BTN", "SB", "BB"],
    6: ["LJ", "HJ", "CO", "BTN", "SB", "BB"],
    7: ["UTG", "LJ", "HJ", "CO", "BTN", "SB", "BB"],
    8: ["UTG", "UTG+1", "LJ", "HJ", "CO", "BTN", "SB", "BB"],
    9: ["UTG", "UTG+1", "UTG+2", "LJ", "HJ", "CO", "BTN", "SB", "BB"],
}

PRIOR = CLASS_SIZE / CLASS_SIZE.sum()  # probability of being dealt each class


@dataclass(frozen=True)
class TableConfig:
    players: int = 8
    stack: float = 10.0  # bb, including blinds/antes posted
    ante: float = 0.0    # bb per player
    sb: float = 0.5
    bb: float = 1.0
    bunching: bool = False  # model card removal from folded players (Monte Carlo estimate)
    payouts: tuple = ()     # prize shares for 1st, 2nd, ...; empty = chip EV (no ICM)
    stacks: tuple = ()      # optional stack per seat (UTG ... BB), overriding `stack`

    @property
    def positions(self) -> list[str]:
        return POSITION_NAMES[self.players]

    def posted(self) -> np.ndarray:
        p = np.full(self.players, self.ante)
        p[-2] += self.sb
        p[-1] += self.bb
        return p

    def dead_money(self) -> float:
        return float(self.posted().sum())

    def stack_vec(self) -> np.ndarray:
        """Starting stack of every seat (bb, blinds and antes included)."""
        if self.stacks:
            return np.array(self.stacks, dtype=float)
        return np.full(self.players, float(self.stack))

    def effective(self, a: int, b: int) -> float:
        """Effective stack between two seats: the most either can win from the other."""
        st = self.stack_vec()
        return float(min(st[a], st[b]))

    def showdown_stacks(self, opener: int, caller: int, opener_wins: bool) -> np.ndarray:
        """Final stacks when `opener` and `caller` are all-in and one of them wins.

        Each puts in the effective stack (the bigger stack keeps the excess); the pot also
        holds everyone else's blinds and antes.
        """
        st0, posted = self.stack_vec(), self.posted()
        eff = self.effective(opener, caller)
        pot = 2 * eff + posted.sum() - posted[opener] - posted[caller]
        st = st0 - posted
        st[opener], st[caller] = st0[opener] - eff, st0[caller] - eff
        st[opener if opener_wins else caller] += pot
        return st

    def foldall_stacks(self, winner: int) -> np.ndarray:
        """Final stacks when everyone folds and `winner` takes the blinds and antes."""
        st0, posted = self.stack_vec(), self.posted()
        st = st0 - posted
        st[winner] += posted.sum()
        return st

    def utility(self, stacks) -> np.ndarray:
        """Each seat's payoff (bb) for final chip stacks: chip EV, or ICM bb-equivalents."""
        stacks = np.asarray(stacks, dtype=float)
        st0 = self.stack_vec()
        if not self.payouts:
            return stacks - st0
        from .icm import icm_equity
        return icm_equity(stacks, self.payouts) / sum(self.payouts) * stacks.sum() - st0

    def walk_values(self) -> np.ndarray:
        """Payoffs when everyone folds to the big blind, who wins the blinds and antes."""
        return self.utility(self.foldall_stacks(self.players - 1))


@dataclass
class SubgameSolution:
    """Equilibrium for 'folded to opener, opener shoves or folds, callers respond'."""
    opener: int
    shove: np.ndarray                 # P(shove | class), shape (169,)
    call: dict[int, np.ndarray]       # caller position -> P(call | class)
    ev_shove: np.ndarray              # opener EV (bb) of shoving per class vs equilibrium
    ev_fold: float                    # opener EV of folding (= -posted)
    ev_call: dict[int, np.ndarray]    # caller EV of calling per class
    ev_fold_caller: dict[int, float]
    caller_reach: dict[int, np.ndarray]   # opener class distribution seen by caller (unnormalised)
    exploitability: float = 0.0       # sum over players of best-response gain (bb/hand)
    iterations: int = 0
    trace: list = field(default_factory=list)  # (iteration, exploitability) checkpoints
    seat_values: np.ndarray | None = None      # every seat's EV once the action is folded to the opener


@dataclass
class Solution:
    config: TableConfig
    subgames: dict[int, SubgameSolution] = field(default_factory=dict)

    def opener_strategy(self, pos: int) -> SubgameSolution:
        return self.subgames[pos]

    @property
    def exploitability(self) -> float:
        return max(sg.exploitability for sg in self.subgames.values())


class SubgameSolver:
    def __init__(self, cfg: TableConfig, opener: int, E: np.ndarray, W: np.ndarray, bunching: dict | None = None,
                 fold_values: np.ndarray | None = None):
        """bunching: optional {seat: r} where r[i] = P(seat holds class i | folded to opener) / PRIOR[i].

        Without it every seat's hand is drawn from the full deck (minus the opener's cards).
        With it, each seat's class distribution is reweighted to account for the cards held by
        players who already folded (card bunching), estimated by Monte Carlo in montecarlo.py.

        fold_values: every seat's payoff if the opener folds (the value of the next sub-game).
        Only needed under ICM; in chip EV folding simply loses what was posted.
        """
        self.cfg, self.p = cfg, opener
        n_seats = cfg.players
        self.callers = list(range(opener + 1, n_seats))
        self.E, self.W = E, W
        ones = np.ones(N_CLASSES)
        bunching = bunching or {}
        self.r_open = bunching.get(opener, ones)
        self.Wq = {q: W * bunching.get(q, ones)[None, :] for q in self.callers}         # joint weights, opener i x caller j
        self.Wnq = {q: Wq / Wq.sum(axis=1, keepdims=True) for q, Wq in self.Wq.items()}  # P(caller j | opener i)
        posted = cfg.posted()
        self.posted = posted
        # Final stacks and payoffs (one value per seat) for each way the hand can end.
        self.U_foldall = cfg.utility(cfg.foldall_stacks(opener))   # everyone folds to the shove
        self.U_win, self.U_lose = {}, {}                           # opener beats / loses to caller q
        for q in self.callers:
            self.U_win[q] = cfg.utility(cfg.showdown_stacks(opener, q, True))
            self.U_lose[q] = cfg.utility(cfg.showdown_stacks(opener, q, False))
        self.fold_values = -posted.copy() if fold_values is None else np.asarray(fold_values, float)
        if fold_values is None and cfg.payouts:
            raise ValueError("ICM sub-games need fold_values (solve them with solver.solve)")
        self.fold_win = float(self.U_foldall[opener])
        # Showdown payoffs. E[i, j] = opener's equity (ties count half), so a tie is treated as
        # half a win and half a loss; that is exact in chips and a close approximation under ICM.
        self.M_open = {q: self.Wnq[q] * (E * self.U_win[q][opener] + (1 - E) * self.U_lose[q][opener])
                       for q in self.callers}                                                     # [i, j]
        self.M_call = {q: self.Wq[q] * (E * self.U_win[q][q] + (1 - E) * self.U_lose[q][q])
                       for q in self.callers}                                                     # [i, j] unnormalised
        self.EWq = {q: self.Wnq[q] * E for q in self.callers}

    # --- value computations given strategies -------------------------------------------
    def continuation(self, c):
        """G[q][i, k]: payoff to seat k when the opener holds i and seats up to q have folded.

        G[p] (p = opener) is the value of shoving for every seat; G[q][:, q] is caller q's
        value of folding (it depends on what the players behind do only under ICM).
        """
        G = {}
        g = np.broadcast_to(self.U_foldall, (N_CLASSES, self.cfg.players)).copy()
        for q in reversed(self.callers):
            G[q] = g
            a = self.EWq[q] @ c[q]                 # P(q calls and opener wins | i)
            b = self.Wnq[q] @ c[q] - a             # P(q calls and opener loses | i)
            g = a[:, None] * self.U_win[q][None, :] + b[:, None] * self.U_lose[q][None, :] + (1 - a - b)[:, None] * g
        G[self.p] = g
        return G

    def opener_values(self, s, c):
        """EV(shove | i) for the opener, given callers' call probabilities c[q]."""
        return self.continuation(c)[self.p][:, self.p]

    def caller_reach(self, s, c):
        """For each caller q: unnormalised weight of opener holding i when action reaches q."""
        reach = {}
        r = s * PRIOR * self.r_open / CLASS_SIZE  # per-combo weight (W already counts combos)
        for q in self.callers:
            reach[q] = r.copy()
            r = r * (1 - self.Wnq[q] @ c[q])
        return reach

    def caller_values(self, reach_q, q, G=None):
        """Counterfactual values (unnormalised) of call / fold for caller q per class j."""
        v_call = reach_q @ self.M_call[q]
        if G is None or not self.cfg.payouts:
            v_fold = -self.posted[q] * (reach_q @ self.Wq[q])
        else:
            v_fold = (reach_q * G[q][:, q]) @ self.Wq[q]
        return v_call, v_fold

    def seat_values(self, s, c) -> np.ndarray:
        """Expected payoff of every seat once the action is folded to the opener (all hands)."""
        G = self.continuation(c)[self.p]
        prior = PRIOR * self.r_open / (PRIOR * self.r_open).sum()
        return prior @ (s[:, None] * G + (1 - s)[:, None] * self.fold_values[None, :])

    # --- CFR+ ------------------------------------------------------------------------------
    def solve(self, iterations: int = 3000, variant: str = "cfr+", trace_at=()) -> SubgameSolution:
        """Run CFR+ (default) or vanilla CFR for `iterations` iterations.

        variant "cfr+": regret matching+ (regrets floored at 0), alternating updates,
                        linear averaging (iteration t weighted by t)  [Tammelin 2014]
        variant "cfr":  plain regret matching, simultaneous updates,
                        uniform averaging                              [Zinkevich et al. 2007]
        trace_at: iterations at which to record exploitability of the average strategy
                  (stored in the result's `trace` attribute as (t, exploitability) pairs).
        """
        plus = variant == "cfr+"
        icm = bool(self.cfg.payouts)
        n = N_CLASSES
        R_s = np.zeros((n, 2))   # regrets for [fold, shove]
        R_c = {q: np.zeros((n, 2)) for q in self.callers}  # [fold, call]
        avg_s = np.zeros(n); wsum = 0.0
        avg_c = {q: np.zeros(n) for q in self.callers}
        cur_c = {q: np.full(n, 0.5) for q in self.callers}
        cur_s = np.full(n, 0.5)
        floor = (lambda R: np.maximum(R, 0)) if plus else (lambda R: R)
        trace, trace_at = [], set(trace_at)

        def rm(R):
            pos = np.maximum(R, 0)
            tot = pos.sum(axis=1)
            return np.where(tot > 0, pos[:, 1] / np.where(tot > 0, tot, 1), 0.5)

        for t in range(1, iterations + 1):
            # opener update
            cur_s = rm(R_s)
            old_s = cur_s
            ev_sh = self.opener_values(cur_s, cur_c)
            ev_f = self.fold_values[self.p]
            v = cur_s * ev_sh + (1 - cur_s) * ev_f
            R_s = floor(R_s + np.stack([ev_f - v, ev_sh - v], axis=1))
            if plus:
                cur_s = rm(R_s)  # alternating: callers respond to the updated opener
            # callers update in order
            reach = self.caller_reach(cur_s, cur_c)
            G = self.continuation(cur_c) if icm else None
            for q in self.callers:
                cur_c[q] = rm(R_c[q])
                vc, vf = self.caller_values(reach[q], q, G)
                v = cur_c[q] * vc + (1 - cur_c[q]) * vf
                R_c[q] = floor(R_c[q] + np.stack([vf - v, vc - v], axis=1))
                if plus:
                    cur_c[q] = rm(R_c[q])
                    reach = self.caller_reach(cur_s, cur_c)
            w = t if plus else 1.0
            avg_s += w * (cur_s if plus else old_s)
            for q in self.callers:
                avg_c[q] += w * cur_c[q]
            wsum += w
            if t in trace_at:
                trace.append((t, self.package(avg_s / wsum, {q: avg_c[q] / wsum for q in self.callers}).exploitability))

        s = avg_s / wsum
        c = {q: avg_c[q] / wsum for q in self.callers}
        sol = self.package(s, c, iterations)
        sol.trace = trace
        return sol

    def package(self, s, c, iterations=0) -> SubgameSolution:
        G = self.continuation(c)
        ev_sh = G[self.p][:, self.p]
        ev_f = float(self.fold_values[self.p]) + 0.0  # avoid printing -0.00
        reach = self.caller_reach(s, c)
        ev_call, ev_fold_c = {}, {}
        prior = PRIOR * self.r_open / (PRIOR * self.r_open).sum()
        expl = float(prior @ (np.maximum(ev_sh, ev_f) - (s * ev_sh + (1 - s) * ev_f)))
        for q in self.callers:
            vc, vf = self.caller_values(reach[q], q, G)
            norm = reach[q] @ self.Wq[q]  # weight of reaching q holding class j (per combo of j)
            safe = np.where(norm > 0, norm, 1)
            ev_call[q] = vc / safe
            # folding's value barely depends on the caller's own cards; report its average
            ev_fold_c[q] = float(vf.sum() / norm.sum()) + 0.0 if norm.sum() > 0 else float(-self.posted[q])
            # caller best-response gain, in bb per hand dealt (reach-weighted)
            gain = np.maximum(vc, vf) - (c[q] * vc + (1 - c[q]) * vf)
            expl += float(gain.sum()) / 1225.0  # 1225 = C(50,2) caller combos per opener combo
        sol = SubgameSolution(self.p, s, c, ev_sh, ev_f, ev_call, ev_fold_c, reach, expl, iterations)
        sol.seat_values = self.seat_values(s, c)
        return sol


CACHE_DIR = Path.home() / ".gto_trainer" / "cache"


def _solve_all(cfg: TableConfig, E, W, iterations: int, weights: dict | None = None) -> Solution:
    """Solve every opener's sub-game, from the SB backwards (the BB never opens)."""
    sol = Solution(cfg)
    nxt = cfg.walk_values()  # folded to the BB: it wins the blinds and antes
    for p in reversed(range(cfg.players - 1)):
        fv = nxt if cfg.payouts else None
        sg = SubgameSolver(cfg, p, E, W, (weights or {}).get(p), fold_values=fv).solve(iterations)
        sol.subgames[p] = sg
        nxt = sg.seat_values
    sol.subgames = dict(sorted(sol.subgames.items()))
    return sol


@lru_cache(maxsize=64)
def solve(players: int = 8, stack: float = 10.0, ante: float = 0.0, iterations: int = 3000,
          use_disk_cache: bool = True, bunching: bool = False, payouts: tuple = (), stacks: tuple = ()) -> Solution:
    """Solve every opening sub-game for this table. Results are cached in memory and on disk.

    bunching=True also accounts for the cards held by players who folded earlier: card-removal
    weights are estimated by Monte Carlo from the plain solution, the game is re-solved with them,
    and this is repeated once more so the weights match the strategies they produce.

    payouts=(0.5, 0.3, 0.2) scores results in tournament money (ICM) instead of chips.

    stacks=(UTG, ..., BB) gives every seat its own stack; each all-in is then played for the
    effective stack (the smaller of the two), and `stack` is ignored.
    """
    if players not in POSITION_NAMES:
        raise ValueError(f"players must be 2..9, got {players}")
    if not 1 <= stack <= 50:
        raise ValueError("stack must be between 1 and 50 bb")
    payouts = tuple(round(float(x), 6) for x in payouts or ())
    stacks = tuple(round(float(x), 4) for x in stacks or ())
    if stacks:
        if len(stacks) != players:
            raise ValueError(f"need {players} stacks (one per seat, UTG first), got {len(stacks)}")
        if min(stacks) < 1 or max(stacks) > 100:
            raise ValueError("each stack must be between 1 and 100 bb")
        if len(set(stacks)) == 1:  # all equal: same as the plain game, share its cache
            stack, stacks = stacks[0], ()
    cfg = TableConfig(players=players, stack=float(stack), ante=float(ante), bunching=bunching, payouts=payouts,
                      stacks=stacks)
    E, W = load_tables()
    tag = hashlib.sha1(E.tobytes()).hexdigest()[:10]  # invalidates the cache if the equity table is rebuilt
    icm_tag = "_icm" + "-".join(f"{x:g}" for x in payouts) if payouts else ""
    if stacks:
        icm_tag += "_st" + "-".join(f"{x:g}" for x in stacks)
    path = CACHE_DIR / f"{players}max_{stack:g}bb_ante{ante:g}_it{iterations}{'_bunch' if bunching else ''}{icm_tag}_{tag}.pkl"
    if use_disk_cache and path.exists():
        try:
            with path.open("rb") as f:
                return pickle.load(f)
        except Exception:
            pass
    if bunching:
        from .montecarlo import estimate_bunching
        current = solve(players, stack, ante, iterations, use_disk_cache, False, payouts, stacks)
        for rnd in range(2):
            weights = estimate_bunching(cfg, current, samples=2_000_000, seed=rnd)
            current = _solve_all(cfg, E, W, iterations, weights)
        sol = current
    else:
        sol = _solve_all(cfg, E, W, iterations)
    if use_disk_cache:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("wb") as f:
                pickle.dump(sol, f)
        except OSError:
            pass
    return sol


def solve_config(cfg: TableConfig, iterations: int = 3000) -> Solution:
    """solve() for a TableConfig."""
    return solve(cfg.players, cfg.stack, cfg.ante, iterations, bunching=cfg.bunching, payouts=cfg.payouts,
                 stacks=cfg.stacks)


def range_percent(strategy: np.ndarray) -> float:
    """Share of all 1326 starting combos covered by a strategy, in %."""
    return float(100 * (strategy * CLASS_SIZE).sum() / CLASS_SIZE.sum())


def as_dict(sol: Solution) -> dict:
    """JSON-friendly export of a solution (used by the web trainer)."""
    cfg = sol.config
    out = {"players": cfg.players, "stack": cfg.stack, "ante": cfg.ante,
           "positions": cfg.positions, "classes": CLASS_NAMES,
           "exploitability": sol.exploitability, "payouts": list(cfg.payouts), "subgames": {}}
    if cfg.stacks:
        out["stacks"] = [float(x) for x in cfg.stacks]
    r = lambda a: [round(float(x), 4) for x in a]
    for p, sg in sol.subgames.items():
        out["subgames"][cfg.positions[p]] = {
            "shove": r(sg.shove), "ev_shove": r(sg.ev_shove), "ev_fold": sg.ev_fold,
            "callers": {cfg.positions[q]: {"call": r(sg.call[q]), "ev_call": r(sg.ev_call[q]),
                                           "ev_fold": sg.ev_fold_caller[q]} for q in sg.call},
        }
    return out
