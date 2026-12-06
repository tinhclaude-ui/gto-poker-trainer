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
from .cards import CLASS_NAMES, combo_str
from .solver import TableConfig, solve
from .strategies import GTOStrategy
from .table import HandRecord, act, deal, settle

HISTORY = Path.home() / ".gto_trainer" / "history.jsonl"


def log_decision(rec: dict, path: Path = HISTORY):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def find_spot(cfg: TableConfig, hero: int, rng, max_tries: int = 1000):
    """Deal until the hero (fixed position) faces a real decision under GTO bot play."""
    bots = [GTOStrategy()] * cfg.players
    for _ in range(max_tries):
        hole, classes, rest = deal(cfg.players, rng)
        rec = act(cfg, bots, hole, classes, rng, stop_at=hero)
        if rec.caller is not None:
            continue  # someone already called: hero just folds
        if rec.opener is None and hero == cfg.players - 1:
            continue  # walk in the BB
        return hole, classes, rest, rec
    raise RuntimeError("could not find a decision spot")


def make_decision(cfg, rec: HandRecord, hero: int) -> Decision:
    sol = solve(cfg.players, cfg.stack, cfg.ante)
    cls = rec.classes[hero]
    if rec.opener is None:
        return open_decision(sol, hero, cls)
    return call_decision(sol, rec.opener, hero, cls)


def run(players=8, stack=10.0, ante=0.0, hands=20, position=None, seed=None,
        input_fn=input, out=print, history: Path = HISTORY, explain="always"):
    cfg = TableConfig(players=players, stack=stack, ante=ante)
    rng = np.random.default_rng(seed)
    out(f"\n=== GTO push/fold trainer: {players}-handed, {stack:g} bb stacks"
        + (f", {ante:g} bb ante" if ante else "") + " ===")
    out("Solving the equilibrium (CFR+)...")
    sol = solve(players, stack, ante)
    out(f"Done. Exploitability {sol.exploitability*1000:.2f} mbb/hand (0 = perfect Nash).")
    out("Answer s = shove/call, f = fold, q = quit.\n")
    session = []
    for n in range(1, hands + 1):
        hero = rng.integers(cfg.players) if position is None else cfg.positions.index(position)
        hole, classes, rest, rec = find_spot(cfg, int(hero), rng)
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
