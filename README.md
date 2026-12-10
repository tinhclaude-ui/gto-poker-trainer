# tinh's GTO/Push Fold Trainer

A game-theory-optimal (GTO) push/fold solver and trainer for **8-handed**
(2 to 9 players) No-Limit Texas Hold'em.

* **Solver:** Counterfactual Regret Minimisation (CFR+) computes the Nash
  equilibrium shove and call frequencies for all 169 starting hands in every
  seat, at any stack depth, and verifies them with exact best responses
  (exploitability ≈ 0.002 milli-big-blinds per hand).
* **EV for every hand:** the expected value in big blinds of shoving, calling and
  folding, built from a Monte Carlo equity table of all 169×169 preflop
  matchups with card removal included.
* **Trainer:** plays real hands against equilibrium bots, grades each decision
  by the EV you gave up, shows the probability math (pot odds, required equity, fold
  equity, your equity against the range) and tracks your progress across sessions.
* **Simulator:** plays tens of thousands of hands between GTO and leaky
  opponents and reports win rates in bb/100 with 95% confidence intervals.
* **Monte Carlo lab:** an equity calculator for any hands, ranges and board
  (exact when possible) and a session simulator that shows how much a winning
  player's results swing and how many hands it takes to prove an edge.

Start with [docs/ALGORITHM.md](docs/ALGORITHM.md) for how it works, with citations,
[docs/GLOSSARY.md](docs/GLOSSARY.md) for every term, and
[docs/RESULTS.md](docs/RESULTS.md) for ranges and simulation results, and
[docs/STUDY_GUIDE.md](docs/STUDY_GUIDE.md) for a lesson plan with range tables in standard notation.
[docs/MONTE_CARLO.md](docs/MONTE_CARLO.md) covers the equity calculator and the session (variance) simulator.

> Earlier versions are kept as frozen snapshots: [`v3/`](v3/VERSION.md) is version 3.

## Quick start

```bash
pip install -e .            # needs Python 3.10+ and numpy
python -m gtotrainer play   # 20 graded hands, 8-handed, 10 bb
python -m gtotrainer stats  # progress across sessions
```

A trainer hand looks like this:

```
--- Hand 4: you are BB with Qh5d (Q5o) ---
Action: UTG folds, UTG+1 folds, LJ folds, HJ folds, CO folds, BTN folds, SB shoves
SB is all-in. Call or fold? [s/f/q] s
Grade: Mistake.  EV(call) = -1.78 bb, best = fold (-1.00 bb), EV lost = 0.78 bb.  GTO: call 0%, fold 100%.
SB's GTO shoving range is 58.4% of hands.
Pot odds: calling costs 9.00 bb more to win a final pot of 20.00 bb, so you need equity ≥ 45.0%.
Your equity vs that range (blockers included) is 41.1%.
EV(call) = 0.411×20.00 − 10 = -1.78 bb; EV(fold) = -1.00 bb.
```

## Commands

| Command | What it does |
|---|---|
| `play [--players 8] [--stack 10] [--position CO] [--hands 20] [--focus open\|call\|leaks]` | Interactive trainer. Answer `s` (shove/call) or `f` (fold). `--focus leaks` drills the seats and spots where your history shows the most EV lost. |
| `play --position BB --vs SB --hand A9o` | Scenario mode: fix your seat, your hand (`AhKd`, `AKs`, `77`, `QQ+`) and/or the shover; anything left out is random. Every hand deals that scenario and GTO grades it. |
| `stats` | Accuracy, EV lost per decision, results with 95% CI, biggest leaks, trend. |
| `chart [--position BTN] [--vs UTG]` | Equilibrium summary, or a 13×13 shoving or calling chart. |
| `ev --position BB --vs BTN --hand K9o` | The full EV and probability breakdown for one decision. |
| `table --position SB` | EV of shove and fold for all 169 hands, sorted. |
| `simulate [--hands 40000] [--seats gto,nit,...]` | Bot simulations with confidence intervals. |
| `equity AhKh "QQ+,AJs+" [--board Th9h2c]` | Monte Carlo (or exact) equity for hands or ranges, 2–9 players, any board. |
| `sessions [--vs station] [--session-hands 1000]` | Bootstrap session simulator: losing-session odds, downswings, hands needed to prove a win rate. |
| `verify --position SB --hand Q7o` | Check a solver EV by simulating real deals. Measures the card-bunching effect the model ignores. |
| `exploit --vs station` | Best response to a leaky player type: how to deviate from GTO and what it is worth. |
| `convergence [--svg out.svg]` | Exploitability vs iterations for vanilla CFR and CFR+. |
| `export` | Write solutions as JSON for the web trainer. |
| `python scripts/make_docs.py` | Regenerate docs/RESULTS.md and the study-guide range tables. |
| `build-equity [--samples 100000]` | Rebuild the equity table (about 17 minutes on 4 cores). |

All commands accept `--players` (2–9), `--stack` (bb), `--ante` (bb) and `--bunching`, which
accounts for the cards held by players who folded, using a Monte Carlo estimate (see
[MONTE_CARLO.md §4](docs/MONTE_CARLO.md#4-checking-the-solver-with-simulation-the-bunching-effect)).
`--seat-stacks 10,10,10,10,10,30,10,5` gives each seat (UTG first, BB last) its own stack.
Everything assumes a cash game (chip EV). For tournaments there is an optional `--icm 50,30,20`
flag that scores results in prize money with the Independent Chip Model (see [ICM.md](docs/ICM.md)).

## Web trainer

`web/` is a browser version of the trainer: a felt table, the range grid for each
spot, a **scenario builder** (pick your seat, hand and spot or randomize them, replay any of your last 30 hands,
and see your GTO score for that scenario), a **"what if" view** (when you fold, the hand is played out anyway with the real cards, so you see the hands you would
have won as well as lost), a **decision history** archive (every past decision with filters, Review and Replay,
sessions that are archived instead of deleted, and download/load of your history file), an **opponents' ranges** panel (what each GTO player calls or shoves with,
plus hypothetical hands drawn from those ranges), a **stack slider** (3–25 bb), cash-game chip EV,
a **Monte Carlo lab** (session simulator and equity calculator), a **range quiz** (paint the range you think GTO plays,
then get scored by EV lost), optional antes, and progress charts stored in your browser.

```bash
python -m gtotrainer export          # refresh web/solutions/*.json (one per table size and stack) and web/equity.json
python -m http.server -d web 8000    # then open http://localhost:8000
```

## How it works, briefly

1. **Equity.** `evaluator.py` scores 7-card hands with numpy bit masks.
   `equity.py` samples 100,000 random boards per class pair, with a standard
   error of 0.16 percentage points or less.
2. **EV.** For each hand, EV(fold) = −posted, EV(call) = equity × pot − stack, and
   EV(shove) = P(all fold) × dead money + Σ P(player q calls) × (equity vs q's calling range × pot − stack).
3. **Equilibrium.** `solver.py` runs CFR+ [Zinkevich et al. 2007; Tammelin
   2014] on each "folded to position p" sub-game: regret matching+, alternating updates,
   linear averaging.
4. **Verification.** Best responses give the exploitability, which is about 0 at the
   result. The heads-up results match published push/fold equilibria (SB
   58% / BB 37% at 10 bb).

## Model assumptions

Push/fold only, at most one caller (no overcalls), cash-game chip EV. Stacks are equal by default; `--seat-stacks` (or "Different per seat" on the web) sets each seat's stack, and all-ins are played for the effective stack.
Cards held by players who folded earlier are ignored by default, and `--bunching` corrects for them.
Each assumption and why it was chosen is in
[ALGORITHM.md §12](docs/ALGORITHM.md#12-approximations-and-limits). Push/fold is
accurate for short stacks (about 15 bb or less). Deeper stacks need raise-sizing and
postflop play, which this project does not model.

## Tests

```bash
pip install -e .[dev] && pytest
```

The tests check hand-category frequencies against exact combinatorics, known
equities, the blocker matrix, solver convergence, the heads-up result against
published values, the best-response property, chip conservation in the
simulator and a scripted trainer session.

## Layout

```
gtotrainer/
  cards.py       cards, 1,326 combos, 169 classes, blocker matrix
  evaluator.py   vectorised 7-card hand evaluator
  equity.py      Monte Carlo equity table (shipped in data/equity_169.npz)
  solver.py      CFR+ push/fold solver, EVs, exploitability
  icm.py         Independent Chip Model (tournament prize equity)
  montecarlo.py  Monte Carlo equity, session simulator, spot verification, bunching
  analysis.py    per-decision EV and probability explanations, range charts
  strategies.py  GTO and leaky bot profiles
  table.py       dealing, action, showdown, simulations
  trainer.py     interactive trainer and progress tracking
  cli.py         command-line interface
web/             browser trainer
docs/            algorithm write-up, glossary, results
tests/
```
