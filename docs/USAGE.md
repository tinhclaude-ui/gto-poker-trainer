# Usage

Every command of the command-line trainer, and what the web trainer offers. Install with `pip install -e .` (Python 3.10+, numpy).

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
[MONTE_CARLO.md §4](MONTE_CARLO.md#4-checking-the-solver-with-simulation-the-bunching-effect)).
`--seat-stacks 10,10,10,10,10,30,10,5` gives each seat (UTG first, BB last) its own stack.
Everything assumes a cash game (chip EV). For tournaments there is an optional `--icm 50,30,20`
flag that scores results in prize money with the Independent Chip Model (see [ICM.md](ICM.md)).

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

