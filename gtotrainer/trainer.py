"""Interactive trainer: you play hands against GTO bots and every decision is graded.

Each decision is logged to a JSON-lines history file so progress can be
tracked across sessions (see `stats`).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .analysis import Decision, call_decision, open_decision
from .cards import CLASS_NAMES, COMBO_CLASS, COMBO_INDEX, combo_str
from .solver import TableConfig, solve
from .strategies import GTOStrategy
from .table import HandRecord, act, deal, settle

HISTORY = Path.home() / ".gto_trainer" / "history.jsonl"


def log_decision(rec: dict, path: Path = HISTORY):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def find_spot(cfg: TableConfig, hero: int, rng, max_tries: int = 5000, spot: str | None = None,
              hand: list | None = None, vs: int | None = None):
    """Deal until the hero (fixed position) faces a real decision under GTO bot play.

    spot: None for any decision, "open" (folded to hero) or "call" (facing a shove).
    hand: optional list of combos (from montecarlo.parse_range) the hero is dealt one of.
    vs: optional position that must be the shover (implies spot "call").
    Other players' cards are dealt at random and they act by the GTO strategy, so a
    shove from `vs` is drawn from its equilibrium range (rejection sampling).
    """
    if vs is not None:
        spot = "call"
        max_tries = max(max_tries, 50_000)
    if spot == "call" and hero == 0:
        spot = "open"  # UTG can never face a shove
    if spot == "open" and hero == cfg.players - 1:
        spot = "call"  # the BB never opens
    bots = [GTOStrategy()] * cfg.players
    for _ in range(max_tries):
        if hand:
            mine = hand[int(rng.integers(len(hand)))]
            deck = rng.permutation([c for c in range(52) if c not in mine])
            others = iter(range(0, 2 * (cfg.players - 1), 2))
            hole = []
            for p in range(cfg.players):
                if p == hero:
                    hole.append(tuple(sorted(mine)))
                else:
                    k = next(others)
                    hole.append(tuple(sorted((int(deck[k]), int(deck[k + 1])))))
            classes = [int(COMBO_CLASS[COMBO_INDEX[h]]) for h in hole]
            rest = deck[2 * (cfg.players - 1):]
        else:
            hole, classes, rest = deal(cfg.players, rng)
        rec = act(cfg, bots, hole, classes, rng, stop_at=hero)
        if rec.caller is not None:
            continue  # someone already called: hero just folds
        if rec.opener is None and hero == cfg.players - 1:
            continue  # walk in the BB
        if spot == "open" and rec.opener is not None or spot == "call" and rec.opener is None:
            continue
        if vs is not None and rec.opener != vs:
            continue
        return hole, classes, rest, rec
    raise RuntimeError("could not find a decision spot")


def choose_drill(cfg: TableConfig, rng, focus: str | None, history: list[dict]):
    """Pick (hero position, spot type) for the next hand.

    focus "open" / "call": only that kind of decision, random seat.
    focus "leaks": 70% of the time pick a (seat, spot) in proportion to the EV you
    have lost there before (at this table size and stack), otherwise random.
    """
    n = cfg.players
    if focus in ("open", "call"):
        seats = range(n - 1) if focus == "open" else range(1, n)
        return int(rng.choice(list(seats))), focus
    if focus == "leaks":
        lost: dict[tuple, float] = {}
        for e in history:
            if e.get("players") == n and e.get("stack") == cfg.stack and e["position"] in cfg.positions:
                k = (cfg.positions.index(e["position"]), e["spot"])
                lost[k] = lost.get(k, 0.0) + e["ev_loss"]
        if lost and rng.random() < 0.7:
            keys = list(lost)
            w = np.array([lost[k] for k in keys]) + 1e-6
            return keys[rng.choice(len(keys), p=w / w.sum())]
    return int(rng.integers(n)), None


def make_decision(cfg, rec: HandRecord, hero: int) -> Decision:
    sol = solve(cfg.players, cfg.stack, cfg.ante, bunching=cfg.bunching, payouts=cfg.payouts, stacks=cfg.stacks)
    cls = rec.classes[hero]
    if rec.opener is None:
        return open_decision(sol, hero, cls)
    return call_decision(sol, rec.opener, hero, cls)


def run(players=8, stack=10.0, ante=0.0, hands=20, position=None, seed=None,
        input_fn=input, out=print, history: Path = HISTORY, explain="always", focus=None, bunching=False, payouts=(),
        hand: str | None = None, vs: str | None = None, stacks=()):
    """Interactive trainer. hand ("AhKd", "AKs", "77", "QQ+"...) and vs (a shover's position)
    fix the scenario; anything left as None is random. The same scenario is dealt every hand."""
    cfg = TableConfig(players=players, stack=stack, ante=ante, bunching=bunching, payouts=tuple(payouts),
                      stacks=tuple(stacks))
    rng = np.random.default_rng(seed)
    out(f"\n=== tinh's GTO/Push Fold Trainer: {players}-handed, {stack:g} bb stacks"
        + (f", {ante:g} bb ante" if ante else "")
        + (", ICM payouts " + "/".join(f"{100*x:g}" for x in payouts) + "%" if payouts else "") + " ===")
    out("Solving the equilibrium (CFR+)...")
    sol = solve(players, stack, ante, bunching=bunching, payouts=tuple(payouts), stacks=tuple(stacks))
    cfg = sol.config  # normalised (equal stacks collapse to the plain game)
    out(f"Done. Exploitability {sol.exploitability*1000:.2f} mbb/hand (0 = perfect Nash).")
    out("Answer s = shove/call, f = fold, q = quit.\n")
    session = []
    combos, vs_pos = None, None
    if hand:
        from .montecarlo import parse_range
        combos = parse_range(hand)
    if vs:
        vs_pos = cfg.positions.index(vs)
        if position is not None and cfg.positions.index(position) <= vs_pos:
            raise ValueError(f"{vs} acts after {position}, so it can't shove into you")
    past = load_history(history) if focus == "leaks" else []
    if focus == "leaks" and not past:
        out("No history yet, so dealing random spots. Leak drilling starts once you have some mistakes on record.")
    for n in range(1, hands + 1):
        hero, spot = choose_drill(cfg, rng, focus, past)
        if position is not None:
            hero = cfg.positions.index(position)
        elif vs_pos is not None and hero <= vs_pos:
            hero = int(rng.integers(vs_pos + 1, cfg.players))
        try:
            hole, classes, rest, rec = find_spot(cfg, int(hero), rng, spot=spot, hand=combos, vs=vs_pos)
        except RuntimeError:
            out("GTO (almost) never reaches that scenario. Try another shover, seat or stack.")
            break
        dec = make_decision(cfg, rec, int(hero))
        names = cfg.positions
        hand_txt = combo_str(*hole[hero])
        before = ", ".join(f"{names[p]} {a}s" for p, a in rec.actions)
        out(f"--- Hand {n}: you are {names[hero]} with {hand_txt} ({CLASS_NAMES[classes[hero]]}) ---")
        out(f"Action: {before or 'you are first to act'}")
        prompt = "Shove or fold? [s/f/q] " if dec.spot == "open" else f"{names[rec.opener]} is all-in. Call or fold? [s/f/q] "
        while True:
            ans = input_fn(prompt).strip().lower()
            if ans in ("s", "f", "q", "c"):
                break
        if ans == "q":
            break
        action = "fold" if ans == "f" else ("shove" if dec.spot == "open" else "call")
        loss = dec.ev_loss(action)
        grade = dec.grade(action)
        gto_line = ", ".join(f"{a} {100*f:.0f}%" for a, f in dec.gto.items())
        out(f"Grade: {grade}.  EV({action}) = {dec.ev[action]:+.2f} bb, best = {dec.best_action} "
            f"({max(dec.ev.values()):+.2f} bb), EV lost = {loss:.2f} bb.  GTO: {gto_line}.")
        if explain == "always" or (explain == "mistakes" and grade not in ("Correct",)):
            out(dec.explanation)
        # finish the hand with the hero's actual choice, then the bots behind
        rec.actions.append((hero, action))
        if action != "fold":
            if dec.spot == "open":
                rec.opener = hero
            else:
                rec.caller = hero
        rec = act(cfg, [GTOStrategy()] * cfg.players, hole, classes, rng, start=hero + 1, rec=rec)
        rec = settle(cfg, rec, rest)
        result = float(rec.net[hero])
        if rec.board and hero in (rec.opener, rec.caller):
            from .montecarlo import equity
            other = rec.caller if hero == rec.opener else rec.opener
            mine, theirs = combo_str(*hole[hero]), combo_str(*hole[other])
            eqr = equity([mine, theirs], samples=20_000, seed=int(rng.integers(1 << 30)), exact_limit=0)
            out(f"All-in: your {mine} vs {names[other]}'s {theirs}: you had {100*eqr.equity[0]:.1f}% equity "
                f"(Monte Carlo, ±{196*eqr.stderr[0]:.1f}) before the board was dealt.")
        verdict = "broke even" if abs(result) < 1e-9 else f"{'won' if result > 0 else 'lost'} {abs(result):.2f} bb"
        out(f"Result: {rec.describe(cfg)} → you {verdict} "
            f"(all-in-adjusted {rec.net_ev[hero]:+.2f} bb).\n")
        entry = {"ts": time.time(), "players": players, "stack": stack, "ante": ante,
                 "position": names[hero], "hand": CLASS_NAMES[classes[hero]], "combo": hand_txt,
                 "spot": dec.spot, "vs": names[rec.opener] if dec.spot == "call" else None,
                 "action": action, "best": dec.best_action, "gto_freq": dec.gto[action],
                 "ev_loss": loss, "grade": grade, "result": result, "result_ev": float(rec.net_ev[hero])}
        log_decision(entry, history)
        session.append(entry)
        past.append(entry)
    if session:
        out(summarise(session, "This session"))
    return session


def load_history(path: Path = HISTORY) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def summarise(entries: list[dict], title="All sessions") -> str:
    if not entries:
        return "No decisions recorded yet. Run `python -m gtotrainer play` first."
    loss = np.array([e["ev_loss"] for e in entries])
    res = np.array([e["result"] for e in entries])
    res_ev = np.array([e["result_ev"] for e in entries])
    correct = np.mean([e["grade"].startswith(("Correct", "Acceptable")) for e in entries])
    n = len(entries)
    def ci(x):
        return 1.96 * x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else float("nan")
    lines = [f"=== {title}: {n} decisions ===",
             f"GTO-consistent decisions: {100*correct:.1f}%",
             f"Average EV lost vs GTO: {loss.mean():.3f} bb/decision (total {loss.sum():.2f} bb)",
             f"Realised result: {res.mean():+.3f} ± {ci(res):.3f} bb/decision (95% CI)",
             f"All-in-adjusted result: {res_ev.mean():+.3f} ± {ci(res_ev):.3f} bb/decision (95% CI)"]
    # biggest leaks by spot
    leaks: dict[tuple, list] = {}
    for e in entries:
        key = (e["position"], e["spot"], e.get("vs"), e["hand"], e["action"])
        leaks.setdefault(key, []).append(e["ev_loss"])
    worst = sorted(leaks.items(), key=lambda kv: -sum(kv[1]))[:5]
    worst = [w for w in worst if sum(w[1]) > 0.01]
    if worst:
        lines.append("Biggest leaks (total EV lost):")
        for (pos, spot, vs, hand, action), ls in worst:
            where = f"{pos} {'open' if spot == 'open' else 'vs ' + str(vs) + ' shove'}"
            lines.append(f"  {where:22s} {hand:4s} you {action:5s} x{len(ls)}  -{sum(ls):.2f} bb")
    if n >= 20:
        half = n // 2
        lines.append(f"Trend: EV lost per decision first half {loss[:half].mean():.3f} → second half {loss[half:].mean():.3f} bb")
    return "\n".join(lines)
