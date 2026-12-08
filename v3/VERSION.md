# Version 3 snapshot

A frozen copy of tinh's GTO/Push Fold Trainer as of version 3 (merged 2026-12-08, pull request #3).
The project root always holds the latest version; this folder does not change.

What version 3 contains:

- **Solver:** CFR+ push/fold equilibrium for 8-handed and heads-up tables, 3–25 bb stacks, optional antes, optional
  card-bunching correction, and optional tournament payouts (ICM, command line only).
- **Monte Carlo:** equity calculator, bootstrap session simulator, spot verification against simulated deals.
- **Trainer:** graded decisions with EV breakdowns, a scenario builder (choose seat, hand and shover, or randomize),
  replay of past hands, opponents' GTO ranges with hypothetical hands, a range quiz and progress tracking.

Run it from this folder exactly like the main project, e.g. `cd v3 && pip install -e . && python -m gtotrainer play`,
or serve the web trainer with `python -m http.server -d v3/web 8000`.
