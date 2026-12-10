# tinh's GTO/Push Fold Trainer

[![tests](https://github.com/tinhclaude-ui/gto-poker-trainer/actions/workflows/tests.yml/badge.svg)](https://github.com/tinhclaude-ui/gto-poker-trainer/actions/workflows/tests.yml)

A game-theory solver and trainer for short-stack No-Limit Hold'em, built from
combinatorics, Monte Carlo simulation and regret minimisation. It computes the
equilibrium ("GTO") strategy for every hand in every seat of an 8-handed table.
It then deals you hands and grades each decision by the expected value you gave up.

![Web trainer grading a call](docs/img/trainer.png)

*Above: the hand won 11.5 bb, but the call was still a −3.07 bb mistake. The trainer
grades the decision, not the luck.*

## The math, in brief

**Combinatorics.** 1,326 starting combos reduce to 169 hand classes. A 169×169
blocker matrix tracks card removal exactly (holding an ace halves an opponent's AA combos,
from 6 to 3). Equities are exact over all C(48,5) = 1,712,304 boards where that is feasible.

**Expected value.** Every action is scored in big blinds:
EV(call) = equity × pot − stack, and EV(shove) adds fold equity, the probability that
everyone behind folds. Break-even equity is the price ÷ the final pot.

**Monte Carlo.** A 169×169 all-in equity table is estimated from about 1.4 billion
simulated showdowns, with a standard error under 0.16 percentage points per entry. The simulator also uses:

- variance reduction (all-in-adjusted results, which shrink confidence intervals about 2.5×);
- a block bootstrap for session swings;
- importance weighting to correct for the cards that folded players took.

**Game theory.** CFR+ (Counterfactual Regret Minimisation) finds the Nash equilibrium.
A best-response check confirms that no opponent can gain more than about
0.000002 bb per hand against it.

Full derivations with worked examples: **[docs/MATH.md](docs/MATH.md)**.

## Results (10 big blinds, 8-handed)

| Seat | UTG | UTG+1 | LJ | HJ | CO | BTN | SB |
|---|---|---|---|---|---|---|---|
| Shove when folded to | 10.8% | 13.0% | 15.3% | 19.5% | 24.9% | 32.5% | 58.4% |

The heads-up result (SB shoves 58%, BB calls 37%) matches published push/fold equilibria.
Over 40,000 simulated hands, the GTO strategy wins +11 bb/100 (± 1.4) against loose callers.

## Try it

```bash
pip install -e .              # Python 3.10+ and numpy
python -m gtotrainer play     # 20 graded hands at an 8-handed table
python -m http.server -d web 8000   # web trainer at http://localhost:8000
```

The web version adds a scenario builder, a history of past decisions, a "what if" view
for hands you folded, and opponents' ranges. All commands are listed in [docs/USAGE.md](docs/USAGE.md).

## Project layout

```
gtotrainer/    solver (CFR+), equity table, hand evaluator, Monte Carlo tools, trainer, CLI
web/           browser trainer (also runs the solver in JavaScript for custom stacks)
tests/         36 tests: combinatorics, known equities, solver convergence, published results
docs/          MATH.md (start here), ALGORITHM.md, MONTE_CARLO.md, RESULTS.md, GLOSSARY.md
v3/            frozen copy of version 3
```

Scope: cash-game chip EV, all-in-or-fold decisions, at most one caller per all-in.
Push/fold is accurate for stacks of about 15 bb or fewer. The trade-offs are explained in
[ALGORITHM.md §12](docs/ALGORITHM.md#12-approximations-and-limits).
