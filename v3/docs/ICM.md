# Tournament payouts: the Independent Chip Model (ICM)

By default the solver scores every result in chips ("chip EV"). That is right
for a cash game, where every chip is worth the same amount of money. In a
tournament with a payout table it is wrong: the chips you win add less prize
money than the chips you lose take away. Add `--icm 50,30,20` (prize % for
1st, 2nd, 3rd, ...) to any command to score results in prize money instead.

```bash
python -m gtotrainer chart --icm 50,30,20                         # 8-max ranges under ICM
python -m gtotrainer ev --position BB --vs SB --hand A9o --icm 50,30,20
python -m gtotrainer play --icm 50,30,20                          # trainer grades with ICM
```

Code: [`gtotrainer/icm.py`](../gtotrainer/icm.py) and the `payouts` option of
`solver.solve`. Tests: [`tests/test_icm.py`](../tests/test_icm.py).

## 1. The model

The Independent Chip Model, usually credited to Malmuth [1] and built on
Harville's model of finishing orders in horse races [2], estimates each
player's share of the prize pool from the chip stacks alone:

* P(player k finishes 1st) = k's stack ÷ all chips.
* Given who finished 1st, 2nd place is filled the same way from the players
  left, and so on down the payout table.
* A player's equity = Σ over places of P(finishing in that place) × that place's payout.

Example: two players with 3,000 and 1,000 chips and a 70/30 payout. The big
stack finishes 1st with probability 0.75, so its equity is
0.75 × 70% + 0.25 × 30% = 60% of the prize pool. It holds 75% of the chips but
only 60% of the money. That gap is the whole point of ICM: chips have
diminishing value.

The model is a heuristic, not a law. Diaconis and Ethier [3] compare it with
the exact finishing probabilities of a gambler's-ruin model and find it close
but not exact. Gilbert [4] shows that it makes players risk-averse, which is
what the solver finds below.

## 2. Units: bb-equivalents

To keep every number in big blinds, the solver reports prize equity as
**bb-equivalents**: share of the prize pool × total chips in play − starting stack.

* With a **winner-take-all** payout, ICM equity equals chip share, so
  bb-equivalents equal chip EV exactly. The test suite checks that the ICM
  solver reproduces the chip-EV solution in this case.
* With **two players and two payouts**, both players are guaranteed 2nd-place
  money and play for the difference, which is again linear in chips. ICM
  changes nothing heads-up (the solver gives SB 58.4% / BB 37.3% either way).
* With 8 players and a 50/30/20 payout, doubling up from 10 bb is worth only
  **+8.0** bb-equivalents, while busting costs **−10.0**.

## 3. The risk premium

In chips, a call is right when your equity beats the pot odds:
equity ≥ amount to call ÷ final pot. Under ICM the threshold becomes

  equity ≥ (EV(fold) − EV(bust)) ÷ (EV(double up) − EV(bust))

The extra equity needed is the **ICM risk premium**. Worked example (8-max,
10 bb, 50/30/20, BB facing an SB shove, from `ev --position BB --vs SB --hand A9o --icm 50,30,20`):

| | Chips | ICM |
|---|---|---|
| Value of folding | −1.00 | −0.89 |
| Value of busting | −10.00 | −10.00 |
| Value of doubling up | +10.00 | +8.00 |
| Equity needed to call | 9 ÷ 20 = **45.0%** | (−0.89 + 10) ÷ (8 + 10) = **50.6%** |

A9o has 57.7% against the SB's range, so it is still a call, but every hand
between 45% and 50.6% that calls in a cash game folds in the tournament.

## 4. Solving with ICM

Two things change in the solver ([ALGORITHM.md §6](ALGORITHM.md#6-the-algorithm-cfr)):

1. **Payoffs.** Each way the hand can end (everyone folds; the shover beats
   caller q; caller q beats the shover) gives every seat a final stack, and
   each seat's payoff is the ICM bb-equivalent of that stack vector. A tie is
   treated as half a win and half a loss, which is exact in chips and a close
   approximation under ICM (only a few percent of all-ins tie).
2. **Folding is no longer worth a fixed amount.** When two other players go
   all-in, someone busts and everyone else moves up the pay ladder, so a player
   who folded still gains. In chips, folding is always worth −(what you posted),
   so each "folded to position p" sub-game can be solved on its own. Under ICM the
   value of folding is the value of the rest of the hand. The solver therefore works
   **backwards** (backward induction): first the SB sub-game, whose fold value is
   the BB's walk, then the BTN, using the SB sub-game's expected payoffs to
   every seat as its fold value, and so on up to UTG. Inside each sub-game, a
   caller's fold value is computed the same way from the players behind them.

The result is still an equilibrium (exploitability 0.003 mbb/hand at 8-max,
10 bb), but the game is no longer zero-sum: what one player gains is not what
another loses, because some prize money shifts to the players who sat out the
pot.

## 5. What changes at an 8-handed table

8-max, 10 bb, no ante, 50/30/20 payout. Shove % when folded to; call % for the
big blind facing that shove.

| Position | Shove (chips) | Shove (ICM) | BB calls (chips) | BB calls (ICM) |
|---|---|---|---|---|
| UTG | 10.8 | 9.6 | 6.2 | 4.8 |
| UTG+1 | 13.0 | 12.6 | 8.3 | 5.3 |
| LJ | 15.3 | 14.4 | 10.0 | 5.9 |
| HJ | 19.5 | 19.4 | 13.1 | 7.5 |
| CO | 24.9 | 24.7 | 16.9 | 10.0 |
| BTN | 32.5 | 36.1 | 24.1 | 14.3 |
| SB | 58.4 | 62.3 | 37.3 | 26.4 |

What it teaches:

* **Calling tightens a lot**, by roughly a third to a half. Calling an all-in
  risks your whole tournament, and the risk premium has to be paid.
* **Late-position shoving gets wider.** Because the players behind must call
  tighter, a shove wins the blinds more often (BTN 32.5% → 36.1%, SB 58.4% → 62.3%).
  The aggressor benefits from ICM; the caller pays for it.
* **Early shoves get a little tighter**, and their shape changes. With seven
  very tight callers behind, an UTG shove mostly wins the blinds or runs into a
  big pair. Hands that block those calls (suited aces) shove, while middle
  pairs (55–99) and hands like KQo are within 0.01 bb of folding and the solver
  mixes them almost at random. When two actions are that close, either is fine.
* **SB calling range vs the BB, ICM**: 44+, A2s+, K7s+, Q9s+, JTs, A3o+, K9o+, QJo
  (chips: 22+, A2s+, K2s+, Q7s+, J8s+, T9s, A2o+, K5o+, Q9o+, JTo).

## 6. Limits

* Equal stacks only, so the model fits the start of a final-table-sized
  sit-and-go or a satellite bubble where stacks are close. With unequal stacks
  ICM pressure falls hardest on medium stacks, which this version can't show.
* One hand at a time. ICM ignores future hands, blind increases and skill
  edges ("future game" effects).
* Same push/fold assumptions as the rest of the project (no overcalls).

## References

1. Malmuth, M. (1987). *Gambling Theory and Other Topics*. Two Plus Two Publishing (the source usually credited for applying the Harville model to tournament poker). See also "Independent Chip Model", Wikipedia: https://en.wikipedia.org/wiki/Independent_Chip_Model
2. Harville, D. A. (1973). Assigning probabilities to the outcomes of multi-entry competitions. *Journal of the American Statistical Association*, 68(342), 312–316. https://doi.org/10.1080/01621459.1973.10482425
3. Diaconis, P., & Ethier, S. N. (2022). Gambler's ruin and the ICM. *Statistical Science*, 37(3). arXiv:2011.07610. https://arxiv.org/abs/2011.07610
4. Gilbert, G. T. (2009). The Independent Chip Model and risk aversion. arXiv:0911.3100. https://arxiv.org/abs/0911.3100
5. Chen, B., & Ankenman, J. (2006). *The Mathematics of Poker*. ConJelCo (tournament equity and jam-or-fold play).
