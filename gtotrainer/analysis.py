"""Explain a decision with the underlying probability and EV math.

Everything here is computed from the same equity table and equilibrium that
the solver uses, so the numbers shown to the player are exactly the numbers
behind the "GTO" answer.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .cards import CLASS_NAMES
from .equity import load_tables
from .solver import Solution, range_percent


@dataclass
class Decision:
    spot: str                 # "open" or "call"
    position: int
    opener: int | None
    cls: int
    ev: dict                  # action -> EV in bb
    gto: dict                 # action -> GTO frequency
    explanation: str

    @property
    def best_action(self) -> str:
        return max(self.ev, key=self.ev.get)

    def ev_loss(self, action: str) -> float:
        return max(self.ev.values()) - self.ev[action]

    def grade(self, action: str) -> str:
        loss = self.ev_loss(action)
        if self.gto[action] >= 0.5 or loss < 0.02:
            return "Correct"
        if self.gto[action] >= 0.05:
            return "Acceptable (GTO mixes here)"
        return "Small mistake" if loss < 0.25 else ("Mistake" if loss < 1.0 else "Blunder")


def _showdown_payoffs(cfg, opener: int, caller: int):
    """(opener wins, opener loses) payoff vectors for every seat, in bb (chips or ICM bb-equivalents)."""
    return (cfg.utility(cfg.showdown_stacks(opener, caller, True)),
            cfg.utility(cfg.showdown_stacks(opener, caller, False)))


def _icm_note(cfg) -> str:
    pays = "/".join(f"{100*x:g}" for x in cfg.payouts)
    return (f"Tournament payouts {pays}% (ICM): values are prize money expressed in bb-equivalents, "
            f"so busting costs more than doubling up gains.")


def open_decision(sol: Solution, pos: int, cls: int) -> Decision:
    cfg = sol.config
    sg = sol.subgames[pos]
    E, W = load_tables()
    Wn = W[cls] / W[cls].sum()
    posted = cfg.posted()
    names = cfg.positions
    st0 = cfg.stack_vec()
    S = float(st0[pos])
    lines = [f"Folded to you in {names[pos]} with {CLASS_NAMES[cls]}, {S:g} bb deep, {cfg.players}-handed."]
    if cfg.payouts:
        lines.append(_icm_note(cfg))
        lines.append(f"EV(fold) = {sg.ev_fold + 0.0:+.2f} bb: what you posted, valued in prize money "
                     f"(including the chance that players behind you bust each other).")
    else:
        lines.append(f"Folding gives up only what you have already posted: EV(fold) = {sg.ev_fold + 0.0:+.2f} bb.")
    through = 1.0
    parts = []
    for q in sorted(sg.call):
        pc = float(Wn @ sg.call[q])
        if pc > 0:
            eq = float((Wn * sg.call[q]) @ E[cls] / pc)
            eff = cfg.effective(pos, q)
            pot = 2 * eff + posted.sum() - posted[pos] - posted[q]
            uw, ul = _showdown_payoffs(cfg, pos, q)
            parts.append((names[q], through * pc, eq, pot, float(uw[pos]), float(ul[pos]), eff))
        through *= 1 - pc
    lines.append(f"If you shove, everyone folds {100*through:.1f}% of the time and you win "
                 f"{posted.sum() - posted[pos]:.2f} bb of blinds/antes.")
    be = (S - posted[pos]) / (S + posted.sum() - posted[pos])
    if not cfg.payouts:
        lines.append(f"Break-even for a pure bluff (a hand that never wins when called): everyone must fold "
                 f"{100*be:.1f}% of the time = {S - posted[pos]:.2f} risked ÷ ({S - posted[pos]:.2f} risked + "
                 f"{posted.sum() - posted[pos]:.2f} to win). "
                 f"Below that, the shove needs equity when called to make up the difference.")
    for name, p, eq, pot, uw, ul, eff in parts:
        if p >= 0.005:
            head = (f"  {name} calls {100*p:.1f}% of the time (range {range_percent(sg.call[names.index(name)]):.1f}% of hands); "
                    f"your equity vs that range is {100*eq:.1f}% → EV when called = ")
            if cfg.payouts:
                lines.append(head + f"{eq:.3f}×({uw:+.2f}) + {1-eq:.3f}×({ul:+.2f}) = {eq*uw + (1-eq)*ul:+.2f} bb "
                             f"(ICM value of doubling up × P(win) + of busting × P(lose)).")
            else:
                lines.append(head + f"{eq:.3f}×{pot:.1f} − {eff:g} = {eq*pot - eff:+.2f} bb"
                             + (f" (all-in for {eff:g} bb, the shorter stack)." if cfg.stacks else "."))
    lines.append(f"EV(shove) = Σ P(outcome) × payoff = {sg.ev_shove[cls]:+.2f} bb.")
    lines.append(f"GTO shoves {CLASS_NAMES[cls]} here {100*sg.shove[cls]:.0f}% of the time "
                 f"(the full {names[pos]} shoving range is {range_percent(sg.shove):.1f}% of hands).")
    return Decision("open", pos, None, cls,
                    {"shove": float(sg.ev_shove[cls]), "fold": float(sg.ev_fold) + 0.0},
                    {"shove": float(sg.shove[cls]), "fold": 1 - float(sg.shove[cls])},
                    "\n".join(lines))


def call_decision(sol: Solution, opener: int, pos: int, cls: int) -> Decision:
    cfg = sol.config
    sg = sol.subgames[opener]
    E, W = load_tables()
    names = cfg.positions
    posted = cfg.posted()
    reach = sg.caller_reach[pos]
    w = reach * W[:, cls]
    eq = float(w @ (1 - E[:, cls]) / w.sum())
    eff = cfg.effective(opener, pos)
    pot = 2 * eff + posted.sum() - posted[opener] - posted[pos]
    risk = eff - posted[pos]
    need = risk / pot
    st0 = cfg.stack_vec()
    lines = [f"{names[opener]} shoves {st0[opener]:g} bb; folded to you in {names[pos]} with {CLASS_NAMES[cls]}"
             + (f" ({st0[pos]:g} bb stack, so the all-in is for {eff:g} bb)." if cfg.stacks else ".")]
    lines.append(f"{names[opener]}'s GTO shoving range is {range_percent(sg.shove):.1f}% of hands.")
    lines.append(f"Pot odds: calling costs {risk:.2f} bb more to win a final pot of {pot:.2f} bb, "
                 f"so in chips you need equity ≥ {risk:.2f}/{pot:.2f} = {100*need:.1f}%.")
    if cfg.payouts:
        uw, ul = _showdown_payoffs(cfg, opener, pos)
        win_v, lose_v, fold_v = float(ul[pos]), float(uw[pos]), sg.ev_fold_caller[pos]
        need_icm = (fold_v - lose_v) / (win_v - lose_v)
        lines.append(_icm_note(cfg))
        lines.append(f"Under ICM you need equity ≥ (EV(fold) − EV(bust)) ÷ (EV(double up) − EV(bust)) = "
                     f"({fold_v:+.2f} − {lose_v:+.2f}) ÷ ({win_v:+.2f} − {lose_v:+.2f}) = {100*need_icm:.1f}%. "
                     f"The extra {100*(need_icm - need):.1f} points over pot odds is the ICM risk premium.")
        lines.append(f"Your equity vs that range (blockers included) is {100*eq:.1f}%.")
        lines.append(f"EV(call) = {eq:.3f}×({win_v:+.2f}) + {1-eq:.3f}×({lose_v:+.2f}) = {sg.ev_call[pos][cls]:+.2f} bb; "
                     f"EV(fold) = {fold_v:+.2f} bb.")
    else:
        lines.append(f"Your equity vs that range (blockers included) is {100*eq:.1f}%.")
        lines.append(f"EV(call) = {eq:.3f}×{pot:.2f} − {eff:g} = {sg.ev_call[pos][cls]:+.2f} bb; "
                     f"EV(fold) = {sg.ev_fold_caller[pos]:+.2f} bb.")
    lines.append(f"GTO calls {CLASS_NAMES[cls]} here {100*sg.call[pos][cls]:.0f}% of the time "
                 f"(calling range {range_percent(sg.call[pos]):.1f}% of hands).")
    return Decision("call", pos, opener, cls,
                    {"call": float(sg.ev_call[pos][cls]), "fold": float(sg.ev_fold_caller[pos])},
                    {"call": float(sg.call[pos][cls]), "fold": 1 - float(sg.call[pos][cls])},
                    "\n".join(lines))


def chart(strategy: np.ndarray) -> str:
    """13x13 text chart of a strategy (percent), standard layout."""
    from .cards import GRID, CLASS_INDEX
    head = "     " + " ".join(f"{r:>4s}" for r in "AKQJT98765432")
    rows = [head]
    for i, r in enumerate("AKQJT98765432"):
        cells = []
        for j in range(13):
            v = strategy[CLASS_INDEX[GRID[i][j]]]
            cells.append("   ." if v < 0.005 else (" 100" if v > 0.995 else f"{100*v:4.0f}"))
        rows.append(f"{r:>4s} " + " ".join(cells))
    rows.append("  (rows/cols = ranks; upper-right suited, lower-left offsuit, diagonal pairs; numbers = % of the time)")
    return "\n".join(rows)
