# The math behind the trainer

This page covers the probability behind the project in four parts: counting
hands (combinatorics), turning probabilities into expected value, estimating
what can't be counted (Monte Carlo), and finding the equilibrium (game theory).
Every number here comes from the code and can be reproduced. Longer write-ups
are in [ALGORITHM.md](ALGORITHM.md) and [MONTE_CARLO.md](MONTE_CARLO.md).

---

## 1. Combinatorics: counting hands

**Starting hands.** A player gets 2 of 52 cards, so there are C(52,2) = **1,326** combos.
Before the flop only ranks and "suited or not" matter, so these combos fall into
**169 classes**:

| Class type | Classes | Combos each | Total combos |
|---|---|---|---|
| Pairs (AA, 77) | 13 | C(4,2) = 6 | 78 |
| Suited (AKs) | C(13,2) = 78 | 4 | 312 |
| Offsuit (AKo) | 78 | 4·3 = 12 | 936 |
| **Total** | **169** | | **1,326** |

The solver works on 169 classes rather than 1,326 combos, which makes it about
8 times smaller. A "range" such as "10.8% of hands" means 10.8% of the 1,326 combos,
weighted by these counts.

**Card removal (blockers).** Your own cards change what opponents can hold.
With no information, an opponent holds AA with probability 6/1,326 = 1/221.
If you hold one ace, only C(3,2) = 3 AA combos remain out of C(50,2) = 1,225, so the
probability halves. The solver stores this as a 169×169 **blocker matrix**:
W[i, j] counts the pairs of combos (one from class i, one from class j) that share no card.

| Your hand | Opponent's AA combos left |
|---|---|
| 72o | 6 |
| KK | 6 |
| AKo or AKs | 3 |

So a hand like A5s is a better bluff-shove than K5s partly because it *blocks* the
hands that call it.

**Worked example (exact, then checked by simulation).** You hold KK at an 8-handed
table. What is the chance at least one of the 7 opponents holds AA?

Inclusion–exclusion over opponents. Only 4 aces exist, so at most two players can hold AA:

- P(a given opponent has AA) = 6 / C(50,2) = 6/1,225
- P(two given opponents both have AA) = 6/1,225 × 1/C(48,2) = 6/1,225 × 1/1,128
- P(at least one) = 7·(6/1,225) − C(7,2)·(6/1,225)(1/1,128) = **3.419%**

A Monte Carlo check with 1,000,000 random deals gives 3.441% ± 0.036% (95% interval),
which agrees with the exact answer.

**Boards.** Once two hands are known, 48 cards remain and the board is 5 of them:
C(48,5) = **1,712,304** boards. The equity calculator enumerates all of them when it can
(AhKh vs QsQd: exactly 46.21%). The 7-card hand evaluator is tested against the known
category counts out of C(52,7) = 133,784,560 seven-card hands.

---

## 2. From probability to expected value

Every decision is graded in big blinds (bb) of **expected value**: the
probability-weighted average result.

**Calling an all-in.** Call to win a pot P, putting in C more:

    EV(call) = equity × P − stack        EV(fold) = −(chips already posted)
    break-even equity = C / P            (the "pot odds")

Example from the screenshot in the README: UTG shoves 10 bb, you hold J7s. You put in
10 bb to win a 21.5 bb pot, so you need 10 / 21.5 = **46.5%** equity. Against
UTG's 10.8% range (with your blockers counted) J7s has **32.2%**, so
EV(call) = 0.322 × 21.5 − 10 = **−3.07 bb**. Fold.

**Shoving.** Shoving wins in two ways: everyone folds (fold equity), or someone
calls and you win the showdown:

    EV(shove) = P(all fold) × dead money
              + Σ over players q behind:  P(q is the one who calls) × (equity vs q's calling range × pot − stack)

Each player's calling probability depends on your hand through the blocker matrix,
so holding an ace really does make a call less likely.

---

## 3. Monte Carlo: estimating what is too big to count

Some quantities have too many cases to enumerate, so the project estimates them by
averaging random samples. If one sample has standard deviation σ, the average of n
samples has **standard error σ/√n**, and by the central limit theorem the 95% interval is
± 1.96·σ/√n. Four times the samples halves the error.

**The equity table.** The solver needs the all-in equity of every class against
every other class: 169·168/2 = **14,196** matchups. For each one the code draws
100,000 deals of two non-overlapping combos and a random board from the 48 cards left,
which is about 1.4 billion showdowns in total.

- One showdown scores 1, ½ or 0, so σ ≤ 0.5 and the standard error is at most
  0.5/√100,000 = **0.16 percentage points**.
- Card removal is handled by **rejection sampling**: draws where the two hands share a card are thrown away.
- Exact symmetries are enforced: E[i,i] = ½ and E[j,i] = 1 − E[i,j].

**Variance reduction: judging decisions, not luck.** A single all-in result is
very noisy. The simulator also reports the **all-in-adjusted** result, which replaces
each showdown's actual outcome with its expected value (equity × pot). This is a
conditional expectation (Rao–Blackwellisation). It keeps the mean and removes the
luck of the board. In a 40,000-hand simulation the 95% interval on the GTO player's
win rate shrinks from ±3.55 to ±1.41 bb/100. That is the precision of about 6 times
as many hands. The "what if" view for folds uses the same idea (common random numbers):
it plays the hand out on the *same* cards and board you folded, so the comparison is fair.

**Bootstrap: how much do results swing?** Even a real edge loses often in the short run.
The session simulator resamples blocks of real simulated hands (a block bootstrap) to
build thousands of 1,000-hand sessions. With an edge of +11 bb/100 and a standard deviation
of 3.6 bb per hand:

- about **16%** of 1,000-hand sessions still lose, and the normal approximation
  Φ(−μ√n/σ) agrees (16.7%);
- proving the edge at 95% confidence needs n > (1.96·σ/μ)² ≈ **4,100 hands**.

**Importance weighting: correcting the model.** Players who fold tend to hold low cards,
which leaves more aces for the players behind ("card bunching"). The `--bunching`
option deals 2 million random hands, weights each deal by the probability that everyone
in front folded those actual cards, and re-solves with the reweighted hand distributions.
The SB shoving range at 10 bb tightens from 58.4% to 54.8%. Checked against full simulation,
the corrected solver agrees with the simulated EV in 11 of 12 test spots, against 5 of 12 before.

---

## 4. Game theory: what "GTO" means here

A strategy profile is a **Nash equilibrium** when no player can gain by changing their own
strategy. In push/fold poker that is a shoving frequency and a calling frequency for every
seat and every one of the 169 classes.

The solver uses **CFR+** (Counterfactual Regret Minimisation, Tammelin 2014). Each round,
every player measures how much better each action would have done
(the regret) and plays actions in proportion to their positive regret. The average
strategy converges to equilibrium. To check it, the code computes each player's
best possible counter-strategy. At 10 bb, 8-handed, the best counter-strategy gains about
0.000002 bb per hand (the **exploitability**), so the result is an equilibrium for practical purposes.

Result at 10 bb, 8-handed (share of hands to shove when folded to you):

| UTG | UTG+1 | LJ | HJ | CO | BTN | SB |
|---|---|---|---|---|---|---|
| 10.8% | 13.0% | 15.3% | 19.5% | 24.9% | 32.5% | 58.4% |

The pattern follows from the combinatorics above. Each extra player behind you is
another chance to run into a better hand, so early seats must shove tighter.

---

### Key references

- Zinkevich, Johanson, Bowling & Piccione (2007). Regret minimization in games with incomplete information. *NeurIPS*.
- Tammelin (2014). Solving large imperfect information games using CFR+. arXiv:1407.5042.
- Metropolis & Ulam (1949). The Monte Carlo method. *JASA* 44(247).
- Efron (1979). Bootstrap methods: another look at the jackknife. *Annals of Statistics* 7(1).
- Full reference lists are in [ALGORITHM.md](ALGORITHM.md#references) and [MONTE_CARLO.md](MONTE_CARLO.md#references).
