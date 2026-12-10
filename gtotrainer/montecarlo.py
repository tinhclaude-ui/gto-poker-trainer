"""Monte Carlo tools: an equity calculator and a session (variance) simulator.

Equity calculator
-----------------
`equity(["AhKh", "QQ+,AJs+"], board="Ts9h2c")` estimates each player's share of
the pot. Each player is a specific hand ("AhKh") or a range in standard
notation ("QQ+, AJs+, KQo", "77-55", "A5s-A2s", "AK" for suited and offsuit, or
"any"). Every sample deals each player a random combo from their range with no
card overlap (card removal), then completes the board at random. When every
player holds a specific hand and few board completions remain, all of them are
enumerated and the answer is exact.

The standard error of a Monte Carlo equity estimate from n samples is
sqrt(p(1-p)/n) <= 0.5/sqrt(n): 10,000 samples give about +-1 percentage point
at 95% confidence, 100,000 about +-0.3.

Session simulator
-----------------
A winning strategy still loses over short stretches. `sessions()` measures how
often and how badly by *bootstrap resampling* (Efron 1979): it simulates a large
sample of real hands at the table, cuts it into orbits (one hand in every seat,
so positions stay balanced), then builds thousands of independent sessions by
resampling orbits with replacement. From those it reports the distribution of
session results, the probability of being behind, the typical worst
downswing, and how many hands it takes before the win rate is statistically
proven. Resampled results keep the spread of the real results but are shifted to
the all-in-adjusted mean, the lower-noise estimate of the true win rate.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import combinations
from math import comb as comb_count

import numpy as np

from .cards import ALL_COMBOS, RANKS, SUITS, parse_card
from .evaluator import evaluate

# ---------------------------------------------------------------- ranges


def _rank(c: str) -> int:
    return RANKS.index(c.upper())


def _class_combos(hi: int, lo: int, kind: str) -> list[tuple[int, int]]:
    """All combos of one hand class. kind: 'p' pair, 's' suited, 'o' offsuit."""
    out = []
    if kind == "p":
        for s1, s2 in combinations(range(4), 2):
            out.append((hi * 4 + s1, hi * 4 + s2))
    else:
        for s1 in range(4):
            for s2 in range(4):
                if (s1 == s2) == (kind == "s"):
                    out.append((hi * 4 + s1, lo * 4 + s2))
    return [tuple(sorted(c)) for c in out]


def parse_range(text: str) -> list[tuple[int, int]]:
    """Parse a hand or range into a list of distinct combos (low card, high card)."""
    text = text.strip()
    if text.lower() in ("any", "random", "100%"):
        return list(ALL_COMBOS)
    combos: set[tuple[int, int]] = set()
    for tok in re.split(r"[,\s]+", text):
        if not tok:
            continue
        m = re.fullmatch(r"([2-9TJQKA][cdhs])([2-9TJQKA][cdhs])", tok, re.I)
        if m:
            a, b = parse_card(m.group(1)), parse_card(m.group(2))
            if a == b:
                raise ValueError(f"duplicate card in {tok}")
            combos.add(tuple(sorted((a, b))))
            continue
        m = re.fullmatch(r"([2-9TJQKA])([2-9TJQKA])([so]?)(\+?)(?:-([2-9TJQKA])([2-9TJQKA])([so]?))?", tok, re.I)
        if not m:
            raise ValueError(f"cannot parse '{tok}'")
        r1, r2, kind, plus, e1, e2, ekind = m.groups()
        r1, r2 = _rank(r1), _rank(r2)
        if r1 == r2:  # pairs: "77", "77+", "77-55"
            if kind:
                raise ValueError(f"pairs have no suitedness: '{tok}'")
            lo = _rank(e1) if e1 else r1
            top = 12 if plus else r1
            for r in range(min(lo, r1), top + 1):
                combos.update(_class_combos(r, r, "p"))
            continue
        hi, lo = max(r1, r2), min(r1, r2)
        kinds = [kind.lower()] if kind else ["s", "o"]
        if e1:  # "A5s-A2s": same high card, kicker range
            k2 = min(_rank(e1), _rank(e2))
            kick = range(min(lo, k2), max(lo, k2) + 1)
        elif plus:  # "AJs+": kicker up to one below the high card
            kick = range(lo, hi)
        else:
            kick = [lo]
        for k in kick:
            for kd in kinds:
                combos.update(_class_combos(hi, k, kd))
    if not combos:
        raise ValueError(f"empty range '{text}'")
    return sorted(combos)


def parse_board(text: str | None) -> list[int]:
    if not text:
        return []
    cards = [parse_card(x) for x in re.findall(r"[2-9TJQKA][cdhs]", text, re.I)]
    if len(cards) > 5 or len(set(cards)) != len(cards):
        raise ValueError("board must be 0-5 distinct cards")
    return cards


# ---------------------------------------------------------------- equity


@dataclass
class EquityResult:
    players: list[str]
    equity: np.ndarray     # share of the pot, ties split
    win: np.ndarray        # outright wins
    tie: np.ndarray        # any split
    stderr: np.ndarray
    samples: int
    exact: bool

    def table(self) -> str:
        lines = [f"{'Player':28s} {'Equity':>8s} {'Win':>8s} {'Tie':>7s}"
                 + ("" if self.exact else f" {'±95%':>7s}")]
        for k, p in enumerate(self.players):
            ci = "" if self.exact else f" {196*self.stderr[k]:6.2f}%"
            lines.append(f"{p:28s} {100*self.equity[k]:7.2f}% {100*self.win[k]:7.2f}% {100*self.tie[k]:6.2f}%{ci}")
        how = "exact enumeration of" if self.exact else "Monte Carlo,"
        lines.append(f"({how} {self.samples:,} {'boards' if self.exact else 'samples'})")
        return "\n".join(lines)


def _showdown_shares(hands: np.ndarray, boards: np.ndarray):
    """hands (n, P, 2), boards (n, 5) -> (share (n,P), win (n,P), tie (n,P))."""
    n, P, _ = hands.shape
    scores = np.stack([evaluate(np.concatenate([hands[:, k], boards], axis=1)) for k in range(P)], axis=1)
    best = scores.max(axis=1, keepdims=True)
    top = scores == best
    cnt = top.sum(axis=1, keepdims=True)
    share = top / cnt
    return share, top & (cnt == 1), top & (cnt > 1)


def equity(players: list[str], board: str | None = None, samples: int = 100_000, seed: int | None = 0,
           exact_limit: int = 2_000_000) -> EquityResult:
    rng = np.random.default_rng(seed)
    ranges = [np.array(parse_range(p)) for p in players]
    bd = parse_board(board)
    need = 5 - len(bd)
    P = len(players)
    dead_board = set(bd)
    ranges = [r[[not (a in dead_board or b in dead_board) for a, b in r]] for r in ranges]
    if any(len(r) == 0 for r in ranges):
        raise ValueError("a range has no combos left after removing the board cards")

    # Exact enumeration when every player holds one specific hand
    if all(len(r) == 1 for r in ranges):
        hole = [tuple(r[0]) for r in ranges]
        used = set(bd) | {c for h in hole for c in h}
        if len(used) != len(bd) + 2 * P:
            raise ValueError("players' hands overlap")
        rest = [c for c in range(52) if c not in used]
        n_runs = comb_count(len(rest), need)
        if n_runs <= exact_limit:
            runs = np.fromiter((c for comb in combinations(rest, need) for c in comb), dtype=np.int64,
                               count=n_runs * need).reshape(-1, need)
            tot = np.zeros((3, P))
            for a in range(0, len(runs), 250_000):  # chunks keep memory small
                chunk = runs[a:a + 250_000]
                boards = np.concatenate([np.tile(np.array(bd, dtype=np.int64), (len(chunk), 1)), chunk], axis=1)
                hands = np.tile(np.array(hole, dtype=np.int64)[None], (len(chunk), 1, 1))
                for row, x in zip(tot, _showdown_shares(hands, boards)):
                    row += x.sum(0)
            tot /= n_runs
            return EquityResult(players, tot[0], tot[1], tot[2], np.zeros(P), n_runs, True)

    # Monte Carlo: draw a combo for each player, reject overlaps, complete the board
    got, shares, wins, ties = 0, [], [], []
    while got < samples:
        m = int(1.3 * (samples - got)) + 256
        hands = np.stack([r[rng.integers(len(r), size=m)] for r in ranges], axis=1)  # (m, P, 2)
        flat = hands.reshape(m, -1)
        srt = np.sort(flat, axis=1)
        ok = (srt[:, 1:] != srt[:, :-1]).all(axis=1)
        hands, flat = hands[ok], flat[ok]
        k = len(hands)
        if k == 0:
            continue
        keys = rng.random((k, 52))
        keys[np.arange(k)[:, None], flat] = 2.0
        if bd:
            keys[:, bd] = 2.0
        draw = np.argpartition(keys, need, axis=1)[:, :need] if need else np.zeros((k, 0), dtype=np.int64)
        boards = np.concatenate([np.tile(np.array(bd, dtype=np.int64), (k, 1)), draw], axis=1)
        s, w, t = _showdown_shares(hands, boards)
        shares.append(s); wins.append(w); ties.append(t); got += k
    share = np.concatenate(shares)[:samples]
    win = np.concatenate(wins)[:samples]
    tie = np.concatenate(ties)[:samples]
    se = share.std(axis=0, ddof=1) / np.sqrt(len(share))
    return EquityResult(players, share.mean(0), win.mean(0), tie.mean(0), se, len(share), False)


# ---------------------------------------------------------------- sessions


@dataclass
class SessionReport:
    hero: str
    opponents: str
    hands_simulated: int
    winrate: float          # bb/hand (all-in adjusted)
    sd: float               # bb/hand, realised
    session_hands: int
    finals: np.ndarray      # realised result of each simulated session (bb)
    drawdowns: np.ndarray   # worst peak-to-trough fall within each session (bb)
    paths: np.ndarray       # a few cumulative paths for plotting (k, session_hands/n+1)

    def text(self) -> str:
        bb100 = 100 * self.winrate
        f = self.finals
        pct = np.percentile(f, [5, 25, 50, 75, 95])
        need = (1.96 * self.sd / self.winrate) ** 2 if self.winrate > 0 else float("inf")
        lines = [
            f"Hero: {self.hero}  |  Opponents: {self.opponents}",
            f"Win rate (from {self.hands_simulated:,} simulated hands): {bb100:+.2f} bb/100, "
            f"standard deviation {100*self.sd:.0f} bb/100 hands ({self.sd:.2f} bb/hand)",
            "",
            f"{len(f):,} bootstrap sessions of {self.session_hands:,} hands:",
            f"  Average result          {f.mean():+8.1f} bb   (theory: {self.winrate*self.session_hands:+.1f})",
            f"  5% / 25% / median       {pct[0]:+8.1f} / {pct[1]:+.1f} / {pct[2]:+.1f} bb",
            f"  75% / 95%               {pct[3]:+8.1f} / {pct[4]:+.1f} bb",
            f"  Sessions that lose      {100*np.mean(f < 0):7.1f}%",
            f"  Median worst downswing  {np.median(self.drawdowns):8.1f} bb   (worst 5%: {np.percentile(self.drawdowns, 95):.1f} bb)",
        ]
        if self.winrate > 0:
            from math import erf, sqrt
            p_norm = 0.5 * (1 + erf(-self.winrate * self.session_hands / (self.sd * sqrt(2 * self.session_hands))))
            lines += [f"  Normal approximation of P(losing session): {100*p_norm:.1f}%",
                      f"Hands needed before a 95% confidence interval excludes zero: about {need:,.0f}"]
        else:
            lines.append("This strategy loses in the long run, so no sample size proves it wins.")
        return "\n".join(lines)


def sessions(cfg, hero, opponents, session_hands: int = 1000, n_sessions: int = 5000,
             base_hands: int = 40_000, seed: int = 0, keep_paths: int = 40) -> SessionReport:
    """Bootstrap the distribution of session results for `hero` against `opponents` (one profile each seat)."""
    from .table import simulate_detailed

    rng = np.random.default_rng(seed)
    n = cfg.players
    real, adj = simulate_detailed(cfg, [hero] + [opponents] * (n - 1), base_hands, seed)
    real, adj = real[:, 0], adj[:, 0]
    # Keep the realistic spread of real results, but centre them on the all-in-adjusted mean,
    # which estimates the true win rate with far less noise.
    real = real - real.mean() + adj.mean()
    orbits = real[: len(real) // n * n].reshape(-1, n)          # one orbit = hero in every seat once
    k = -(-session_hands // n)
    idx = rng.integers(len(orbits), size=(n_sessions, k))
    per_hand = orbits[idx].reshape(n_sessions, k * n)[:, :session_hands]
    cum = np.cumsum(per_hand, axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.zeros((n_sessions, 1)), cum], axis=1), axis=1)[:, 1:]
    drawdown = (peak - cum).max(axis=1)
    step = max(1, session_hands // 200)
    paths = np.concatenate([np.zeros((keep_paths, 1)), cum[:keep_paths, step - 1::step]], axis=1)
    return SessionReport(hero.name, opponents.name, len(real), float(adj.mean()), float(real.std(ddof=1)),
                         session_hands, cum[:, -1], drawdown, paths)


# ---------------------------------------------------------------- solver verification


@dataclass
class VerifyResult:
    spot: str
    hand: str
    action: str
    samples: int
    mc_ev: float        # Monte Carlo EV of the action (bb)
    mc_se: float
    solver_ev: float    # solver's EV for the same action
    fold_ev: float

    def line(self) -> str:
        diff = self.mc_ev - self.solver_ev
        return (f"{self.spot:18s} {self.hand:4s} {self.action:5s} solver {self.solver_ev:+7.3f}  "
                f"simulated {self.mc_ev:+7.3f} ± {1.96*self.mc_se:5.3f}  diff {diff:+6.3f}  "
                f"({'agrees' if abs(diff) <= 1.96 * self.mc_se + 0.01 else 'differs'})")


def verify_spot(cfg, position: str, hand: str, vs: str | None = None, samples: int = 20_000, seed: int = 0) -> VerifyResult:
    """Check a solver EV by simulating real deals with GTO bots.

    Deals full hands with real cards, keeps only those where the action reaches the hero in
    the requested spot (folded to the hero, or `vs` shoved and everyone between folded), forces the
    hero's shove/call, lets the bots behind act, and averages the hero's all-in-adjusted result.
    Unlike the solver, these deals include the card removal from players who folded earlier, so the
    difference measures that approximation.
    """
    from .cards import CLASS_INDEX, CLASS_COMBOS, COMBO_CLASS, COMBO_INDEX
    from .solver import solve
    from .strategies import GTOStrategy
    from .table import act, settle

    rng = np.random.default_rng(seed)
    P = cfg.positions
    hero = P.index(position)
    cls = CLASS_INDEX[hand]
    sol = solve(cfg.players, cfg.stack, cfg.ante, bunching=cfg.bunching, payouts=cfg.payouts, stacks=cfg.stacks)
    if vs is None:
        sg = sol.subgames[hero]
        solver_ev, fold_ev, action = float(sg.ev_shove[cls]), float(sg.ev_fold), "shove"
    else:
        sg = sol.subgames[P.index(vs)]
        solver_ev, fold_ev, action = float(sg.ev_call[hero][cls]), float(sg.ev_fold_caller[hero]), "call"
    bots = [GTOStrategy()] * cfg.players
    combos = [ALL_COMBOS[k] for k in CLASS_COMBOS[cls]]
    out = []
    while len(out) < samples:
        h = combos[rng.integers(len(combos))]
        deck = np.array([c for c in rng.permutation(52) if c not in h])
        hole, k = [], 0
        for p in range(cfg.players):
            if p == hero:
                hole.append(tuple(h))
            else:
                hole.append(tuple(sorted((int(deck[k]), int(deck[k + 1]))))); k += 2
        rest = deck[k:]
        classes = [int(COMBO_CLASS[COMBO_INDEX[x]]) for x in hole]
        rec = act(cfg, bots, hole, classes, rng, stop_at=hero)
        if rec.caller is not None:
            continue
        if vs is None and rec.opener is not None:
            continue
        if vs is not None and rec.opener != P.index(vs):
            continue
        rec.actions.append((hero, action))
        if action == "shove":
            rec.opener = hero
        else:
            rec.caller = hero
        rec = act(cfg, bots, hole, classes, rng, start=hero + 1, rec=rec)
        rec = settle(cfg, rec, rest)
        out.append(rec.net_ev[hero])
    out = np.array(out)
    spot = f"{position} open" if vs is None else f"{position} vs {vs}"
    return VerifyResult(spot, hand, action, samples, float(out.mean()), float(out.std(ddof=1) / np.sqrt(samples)),
                        solver_ev, fold_ev)


# ---------------------------------------------------------------- bunching estimates for the solver


def estimate_bunching(cfg, sol, samples: int = 400_000, seed: int = 0) -> dict[int, dict[int, np.ndarray]]:
    """Monte Carlo estimate of card bunching for every opening sub-game.

    For sub-game p ("folded to p") returns {seat k >= p: r_k} with
    r_k[i] = P(seat k holds class i | seats 0..p-1 folded) / P(class i).
    Deals are weighted by the probability that every earlier seat folds its actual hand
    under the solution's opening strategy (importance weighting, so no deal is wasted).
    """
    from .cards import COMBO_CLASS, N_CLASSES

    rng = np.random.default_rng(seed)
    n = cfg.players
    cls_of = np.zeros((52, 52), dtype=np.int64)
    for k, (a, b) in enumerate(ALL_COMBOS):
        cls_of[a, b] = cls_of[b, a] = COMBO_CLASS[k]
    fold = [1 - sol.subgames[p].shove for p in range(n - 1)]
    hist = {p: {k: np.zeros(N_CLASSES) for k in range(p, n)} for p in range(n - 1)}
    base = np.zeros(N_CLASSES)
    done = 0
    while done < samples:
        m = min(100_000, samples - done)
        cards = np.argpartition(rng.random((m, 52)), 2 * n, axis=1)[:, :2 * n]
        cls = cls_of[cards[:, 0::2], cards[:, 1::2]]          # (m, n) class of each seat
        base += np.bincount(cls[:, 0], minlength=N_CLASSES)
        w = np.ones(m)
        for p in range(n - 1):
            for k in range(p, n):
                hist[p][k] += np.bincount(cls[:, k], weights=w, minlength=N_CLASSES)
            w = w * fold[p][cls[:, p]]
        done += m
    prior = base / base.sum()
    out = {}
    for p in range(n - 1):
        out[p] = {}
        for k, h in hist[p].items():
            dist = h / h.sum()
            out[p][k] = np.where(prior > 0, dist / np.maximum(prior, 1e-12), 1.0)
    return out
