# How the solver works

This document explains, from first principles, how this project computes
game-theory-optimal (GTO) push/fold strategies for an 8-handed No-Limit
Texas Hold'em table, how it attaches an expected value (EV) to every hand,
and how the trainer and simulator use those numbers. Each step cites its
source. Terms in **bold** are defined in [GLOSSARY.md](GLOSSARY.md).
Bracketed numbers such as [3] refer to the [references](#references) at the end.

Contents

1. [The problem in one paragraph](#1-the-problem-in-one-paragraph)
2. [The game being solved](#2-the-game-being-solved)
3. [Probability layer: hands, combos and equity](#3-probability-layer-hands-combos-and-equity)
4. [Expected value of every action](#4-expected-value-of-every-action)
5. [What "GTO" means: Nash equilibrium](#5-what-gto-means-nash-equilibrium)
6. [The algorithm: CFR+](#6-the-algorithm-cfr)
7. [Measuring correctness: exploitability](#7-measuring-correctness-exploitability)
8. [From heads-up to 8-handed](#8-from-heads-up-to-8-handed)
9. [The trainer: grading a decision](#9-the-trainer-grading-a-decision)
10. [The simulator: statistics over many hands](#10-the-simulator-statistics-over-many-hands)
11. [What the GTO playstyle looks like](#11-what-the-gto-playstyle-looks-like)
12. [Approximations and limits](#12-approximations-and-limits)
13. [How to describe this project](#13-how-to-describe-this-project)
14. [References](#references)

---

## 1. The problem in one paragraph

When stacks are short (roughly 15 big blinds or fewer), good tournament
players simplify No-Limit Hold'em to one decision before the flop: either
go all-in (**shove**, also called "jam" or "push") or fold. If someone has
already shoved, the remaining players can only call or fold. This
**push/fold** game is small enough to solve properly. For every seat at the
table and every one of the 169 starting-hand types, the solver finds how often
to shove or call so that no opponent can profit by changing their own
strategy. That is a **Nash equilibrium** [1, 2]. It also reports the EV of
each action in big blinds, which is what lets the trainer judge decisions.

## 2. The game being solved

* `N` players (8 by default; 2 to 9 supported). Positions in order of action:
  UTG, UTG+1, LJ, HJ, CO, BTN, SB, BB.
* Every player starts with the same **effective stack** of `S` big blinds
  (bb). The small blind posts 0.5 bb, the big blind 1 bb, and everyone may
  post an optional ante `a`. These forced bets are part of `S`.
* Players act in order. The first player to put chips in voluntarily
  (the **opener**) chooses *shove* or *fold*. After a shove, each later player
  chooses *call* or *fold*. If everyone folds, the shover wins the blinds and
  antes (the **dead money**). If someone calls, five board cards are dealt and
  the best five-card hand wins the pot.
* Payoff = net chips won or lost in the hand, measured in bb (**chip EV**).

This is a finite **extensive-form game** of **imperfect information**: you
don't see the other players' cards. Each player's **information set** is
"my position, the action so far, and my hand type".

Push/fold was studied as a solvable game by Miltersen & Sørensen [9] for
heads-up tournaments and by Ganzfried & Sandholm [10] for three players.
Chen & Ankenman give a textbook treatment of "jam-or-fold" [13].

## 3. Probability layer: hands, combos and equity

**Combos.** There are C(52,2) = 1,326 two-card starting hands (combos).
Before the flop the only thing that matters about suits is whether the two
cards share one, so the 1,326 combos fall into 169 **hand classes**:

| Class type | Count | Combos each | Total combos |
|---|---|---|---|
| Pairs (e.g. 77) | 13 | C(4,2) = 6 | 78 |
| Suited (e.g. AKs) | 78 | 4 | 312 |
| Offsuit (e.g. AKo) | 78 | 4×3 = 12 | 936 |

The probability of being dealt a class is its combos ÷ 1,326, so you get
AA with probability 6/1326 ≈ 0.45% and some offsuit hand such as AKo with 12/1326 ≈ 0.9%.

**Card removal (blockers).** Your cards change what an opponent can hold.
If you hold A♠K♠, only C(3,2) = 3 combos of AA remain instead of 6.
`cards.blocker_matrix()` counts, for every pair of classes (i, j), the number
of combo pairs that share no card, `W[i, j]`. Dividing a row by its total
gives the exact conditional distribution `P(opponent holds j | I hold i)`.
The unit tests check that `W` sums to 1,326 × 1,225 ordered pairs and that,
for example, `W[AKs, AA] = 4 × 3`.

**Hand evaluation.** `evaluator.py` ranks any seven cards (two hole cards and
five board cards) using bit masks of ranks and suits. It is vectorised with
numpy so millions of hands can be scored per second. The test suite checks
that the category frequencies on random seven-card hands match the exact
combinatorial values (for example a flush 3.03%, a full house 2.60%,
four of a kind 0.168%).

**Equity.** The **equity** `E[i, j]` of class i against class j is the
probability that i wins the all-in, counting a split pot as half:

    E[i, j] = P(i wins) + ½ · P(tie)

It is estimated by **Monte Carlo simulation** [15]: for each of the
14,196 class pairs, draw 100,000 random non-overlapping combo pairs and random
boards, then average the outcomes. Each estimate is a sample mean of values
between 0 and 1 with variance at most ¼, so its **standard error** is at most
√(0.25 / 100,000) ≈ 0.16 percentage points. Two symmetries hold exactly and
are enforced: `E[i, i] = 0.5` and `E[j, i] = 1 − E[i, j]`. The tests check
well-known equities such as AA vs KK ≈ 82% and AKs vs QQ ≈ 46%.

**Equity against a range.** A **range** is a probability for every hand
class. Your equity against a range R is the weighted average

    eq(i vs R) = Σ_j W[i, j] · R[j] · E[i, j]  ÷  Σ_j W[i, j] · R[j]

which is what the trainer prints as "your equity vs that range (blockers included)".

## 4. Expected value of every action

**Expected value** is the probability-weighted average of the outcomes [12].
All amounts are net chips in bb relative to the start of the hand.
Let `post_k` be what player k posted, `D = Σ post_k` the dead money and `S`
the stack.

**Folding** loses what you posted: `EV(fold) = −post_you`.

**Calling a shove.** If you call and the pot goes to showdown, the final pot is

    pot = 2S + D − post_opener − post_you

and your result is `eq · pot − S`. Calling is right when
`eq · pot − S > −post_you`, which rearranges to the **pot odds** rule

    required equity = (S − post_you) / pot

For example, in the BB facing a 10 bb SB shove you call 9 more into a 20 bb
pot, so you need 45% equity.

**Shoving as the opener.** The opener wins the dead money when everyone folds
and plays an all-in when someone calls. With callers q₁, q₂, … in order and
`c_q(i)` = probability that q calls given you hold i:

    EV(shove | i) =  Σ_q  P(q₁…q_{k−1} fold) · P(q calls) · (eq_vs_q's_calling_range · pot_q − S)
                   + P(everyone folds) · (D − post_you)

The first term covers getting called, the second is **fold equity**. This is
why a weak hand can be a profitable shove: when the blinds are big compared
with the stack, the fold-equity term is worth more than the losses when called.

These formulas are computed for all 169 classes at once using matrix products
(`SubgameSolver.opener_values` and `caller_values` in `solver.py`).

## 5. What "GTO" means: Nash equilibrium

A **strategy** assigns each information set a probability of each action. A
**Nash equilibrium** is a strategy profile in which no player can raise their
own EV by changing only their own strategy [1, 2]. In two-player
**zero-sum** games the equilibrium strategy is also a **minimax** strategy
[3]: it guarantees at least the game's value against *any* opponent, and
every mistake an opponent makes can only help you (or leave you even). Poker
players call such a strategy **GTO (game-theory optimal)**. It is
**unexploitable**. It does not adapt to an opponent's leaks, which is what
an **exploitative** strategy does.

Equilibria in poker often need **mixed strategies**, meaning randomising
between actions with some hands. A hand that is mixed at equilibrium is
exactly **indifferent**, with equal EV for both actions. This is why the trainer
grades by EV lost and not only by "did you match the most frequent action".

## 6. The algorithm: CFR+

**Regret.** After playing a strategy, the regret for an action is how much
better you would have done by always choosing that action instead. Hart &
Mas-Colell's **regret matching** [4] plays each action in proportion to its
positive accumulated regret. If every player does this, their *average*
strategies converge to an equilibrium in two-player zero-sum games.

**Counterfactual regret minimisation (CFR)** [5] applies regret matching
separately at every information set, using **counterfactual values**:
the EV of an action weighted by the probability that the *opponents*
(and chance) play to reach that information set. Zinkevich et al. proved that
minimising regret locally at every information set minimises overall regret,
so the average strategy profile converges to a Nash equilibrium in two-player
zero-sum games. The error shrinks like O(1/√T) after T iterations. Neller & Lanctot [6]
give a readable tutorial.

**CFR+** [7, 8] makes three changes that speed it up by orders of magnitude
in practice and were used to essentially solve heads-up limit Hold'em [11]:

1. **Regret matching+**: accumulated regrets are clipped at zero after every
   update, `R ← max(R + r, 0)`, so an action that looked bad early recovers quickly.
2. **Alternating updates**: players update one at a time, each responding to
   the others' newest strategy.
3. **Linear averaging**: iteration t is weighted by t in the average
   strategy, so early, poor iterations count less (see also Brown & Sandholm's
   discounted CFR [16]).

**What one iteration does here** (`SubgameSolver.solve`):

1. Current opener strategy `s = RM+(R_opener)`.
2. Compute `EV(shove | i)` for all 169 classes given the callers' current
   strategies; update the opener's regrets for shove and fold.
3. For each caller q in turn: compute the opener's range that reaches q
   (opener shoves with i, and everyone between folds), then the counterfactual
   values of call and fold for every class j; update q's regrets.
4. Add `t × current strategy` to each running average.

Each player has one information set per hand class, so a whole layer of
decisions is updated with a few 169×169 matrix–vector products. 3,000
iterations of the whole 8-handed game take under 10 seconds on a laptop, and
solutions are cached in `~/.gto_trainer/cache/`.

## 7. Measuring correctness: exploitability

To check that the output really is an equilibrium, the solver computes for every player the
**best response**, the strategy that maximises their EV against the
others' fixed strategies, and how much that best response would gain over
the strategy actually computed. Summed over players this is called
**NashConv** or **exploitability**, and it is 0 exactly at a Nash
equilibrium [5, 11]. It is reported in **milli-big-blinds per hand**
(mbb/hand, 1/1000 of a bb).

| Table | Stack | Iterations | Exploitability |
|---|---|---|---|
| Heads-up | 10 bb | 3,000 | < 0.001 mbb/hand |
| 8-handed | 10 bb | 500 | 0.051 mbb/hand |
| 8-handed | 10 bb | 3,000 | 0.002 mbb/hand |

**CFR vs CFR+.** `python -m gtotrainer convergence --svg docs/convergence.svg`
runs both variants on the 8-handed, 10 bb game and records the exploitability of
the average strategy (worst sub-game) as iterations increase:

![Exploitability vs iterations](convergence.svg)

| Iterations | Vanilla CFR (mbb/hand) | CFR+ (mbb/hand) |
|---|---|---|
| 1 | 1,786 | 666 |
| 9 | 467 | 69 |
| 109 | 91.3 | 0.86 |
| 994 | 12.8 | 0.017 |
| 3,000 | 4.29 | 0.0024 |

Both get better with more iterations, but CFR+ gets better much faster. From about 100 to about
1,000 iterations, vanilla CFR's exploitability falls about 7× and CFR+'s
about 51×. After 3,000 iterations CFR+ is about 1,800 times closer to equilibrium.
The theory only guarantees O(1/√T) for both [5, 7]. In practice CFR+ usually does far
better, which is why it became the method of choice [7, 8].

For comparison, Bowling et al. [11] called heads-up limit Hold'em
"essentially weakly solved" at 0.986 mbb/hand. This model's game is much
smaller, so it can be solved far more precisely. Those numbers measure
convergence *within the model*. The model's own simplifications are listed in §12.

**External check.** The heads-up 10 bb solution (SB shoves 58.4% of hands,
BB calls 37.3%) is consistent with the widely published heads-up push/fold
("Nash jam/fold") charts. For the method behind those charts, see [9, 13].
A unit test pins this result.

## 8. From heads-up to 8-handed

In games with three or more players, CFR has no general convergence
guarantee, and a Nash equilibrium no longer guarantees a profit [10, 17]. This
project keeps the 8-handed game tractable and verifiable with two modelling
choices (see §12):

* **No overcalls.** Once one player calls the shove, everyone behind folds.
* **No folded-card removal.** Cards held by players who folded earlier are
  not removed when working out later players' hands. Card removal between the two
  all-in players is exact.

With these choices the game separates into independent sub-games, one per
opener ("folded to the CO; CO shoves or folds; BTN, SB, BB call or fold in turn").
Each sub-game is one opener against callers who never interact with each other.
The exploitability check in §7 runs on every sub-game, and all of them reach
about 0.002 mbb/hand, so the computed profile is an equilibrium of the modelled game.
Ganzfried & Sandholm [10] used the same verify-with-best-responses approach
for 3-player jam/fold, and Pluribus [17] showed CFR-based strategies working
in 6-player No-Limit Hold'em in practice.

## 9. The trainer: grading a decision

The trainer (`python -m gtotrainer play` or the web page in `web/`)
deals a real 8-handed hand. Bots act according to the equilibrium, sampling from mixed
strategies, until it is your turn. Then:

* **EV of each action** for your hand class comes from the solver (§4).
* **EV lost** = `max(EV) − EV(your action)`, always ≥ 0. This is the
  standard way solvers score decisions. It separates decision quality from
  the luck of the board.
* **Grade**: *Correct* if GTO plays your action at least half the time or you lose less than
  0.02 bb. *Acceptable* if GTO mixes it in at least 5% of the time.
  Otherwise *Small mistake* (< 0.25 bb), *Mistake* (< 1 bb) or *Blunder*.
* **Explanation**: the actual probability math, including pot odds and required
  equity, your equity against the range, fold equity, and the EV formula with
  your numbers. This lets you learn the reasoning as well as the answer.
* **Tracking**: each decision is appended to `~/.gto_trainer/history.jsonl`
  (CLI) or browser local storage (web). `stats` reports GTO-consistent %,
  EV lost per decision, the result with a 95% confidence interval, your
  biggest leaks and whether EV lost is trending down.

## 10. The simulator: statistics over many hands

`python -m gtotrainer simulate` seats bots and plays tens of thousands of
hands with real cards, rotating the button so every bot plays every seat.

* **bb/100**: big blinds won per 100 hands, the standard win-rate unit.
* **95% confidence interval**: `± 1.96 · s / √n`, where s is the sample
  standard deviation per hand and n the number of hands (normal approximation,
  justified by the **central limit theorem**). If the interval excludes 0,
  the win or loss is statistically significant at the 5% level.
* **All-in adjustment** is a **variance reduction** technique. Each all-in's actual
  result is replaced by its expected value (equity × pot). The mean stays the same,
  but the variance is much smaller. In the runs below the interval shrinks by
  about half, so it takes about four times fewer hands to reach the same certainty.

Experiment 1 tests the defining property of equilibrium: if seven players use GTO, the
eighth cannot gain by deviating. Every deviation loses. Experiment 2 seats
one GTO player with seven copies of a leaky profile. Results are in
[RESULTS.md](RESULTS.md).

## 11. What the GTO playstyle looks like

These patterns show up in the solved charts (`python -m gtotrainer chart`):

* **Position matters most.** At 10 bb, 8-handed, UTG shoves about 11% of hands
  and the BTN about 33%. When folded to, the SB shoves about 58%,
  because only one player is left to wake up with a hand.
* **Shoving ranges are wider than calling ranges.** The shover has fold
  equity and the caller doesn't, so calling needs a stronger hand than shoving.
  Facing a UTG shove, players behind call only about 6% of hands.
* **Ranges widen as stacks shrink.** With less behind, the blinds are a
  bigger share of your stack and fold equity matters more.
* **Blockers and playability show up at the edges.** Ax and Kx hands (which
  block calling hands) and suited connectors (which have good equity when
  called) appear at the edges of ranges.
* **GTO is a baseline, not a read.** It guarantees you can't be exploited
  heads-up and loses nothing to deviations at a GTO table. Against a specific
  opponent who calls too much or too little, an exploitative adjustment earns
  more. The trainer teaches the baseline first. `python -m gtotrainer exploit --vs station`
  then shows the **best response** to a specific player type: the max-EV range
  in every spot against those exact strategies, and how many bb per spot the
  adjustment gains over GTO. Against calling stations, value-shove wider from early
  position (UTG goes from about 11% to 27%), because callers with weak ranges pay off
  your strong hands. Against nits, steal wider and call tighter. The test suite
  checks that the best response never does worse than GTO and gains nothing
  against GTO opponents. That is the equilibrium property again.

## 12. Approximations and limits

Everything below is a deliberate simplification. All of them are standard in
push/fold tools or are clearly labelled:

1. **Push/fold only.** No limping or small raises. This is accurate for short
   stacks (about ≤ 15 bb) and an increasingly rough simplification above that.
2. **Equal stacks by default.** `--seat-stacks 10,10,10,10,10,30,10,5` (or "Different per seat"
   in the web trainer) gives every seat its own stack. An all-in between two players is then
   played for the **effective stack**, the smaller of the two, because nobody can win more than
   they put in; the bigger stack keeps the rest. Only the payoffs change: the pot when q calls p
   becomes 2·min(S_p, S_q) + dead money, so the same CFR+ code solves it. Example (8-max, BTN 30 bb,
   BB 5 bb, others 10 bb): the SB shoves 71.6% instead of 58.4%, because it risks only 5 bb when
   called, and the BB calls 61.8% instead of 37.3%, because it is getting a much better price.
   The web trainer solves custom stacks in the browser with a JavaScript port of the same
   algorithm (`cfrSolve` in web/index.html), which matches the Python solver to within 0.2
   percentage points of range.
3. **No overcalls** in multiway spots (§8). Real equilibria overcall with a
   few premium hands, which would need three-way equities.
4. **No folded-card removal** (§8). [MONTE_CARLO.md §4](MONTE_CARLO.md#4-checking-the-solver-with-simulation-the-bunching-effect)
   measures this "card bunching" by simulation. Late-position shoves at a full table
   are worth about 0.05–0.12 bb less than the model says, and early spots are barely affected.
   The optional `--bunching` mode feeds Monte Carlo estimates of it back into the solver.
   That tightens late-position ranges (SB 58.4% → 54.8% at 10 bb) and brings
   simulation and solver into agreement.
5. **Chip EV by default.** In tournaments, chips aren't worth a fixed amount of
   money. The **Independent Chip Model** [14] converts stacks into prize equity.
   `--icm 50,30,20` solves with ICM payoffs, working backwards from the SB because
   a player who folds still gains when others bust. It tightens calling ranges by a
   third to a half at 8-max, 10 bb. See [ICM.md](ICM.md).
6. **Monte Carlo equities** have about 0.16 percentage points of standard error per
   class pair. This only matters for hands right at the edge of a range,
   which by definition have almost equal EV for both actions.
7. **Hand classes, not combos.** All combos of a class share a strategy. EVs
   are averaged over the combos in a class, with blockers between the two
   all-in players included exactly.

## 13. How to describe this project

A short version for a resume:

> Built an N-player No-Limit Hold'em push/fold solver in Python/numpy using
> Counterfactual Regret Minimisation (CFR+), with exploitability below
> 0.01 mbb/hand. Wrote a vectorised 7-card hand evaluator and a Monte Carlo
> equity engine for all 169×169 preflop matchups, with card removal. Shipped an interactive
> trainer (CLI and web) that grades decisions by EV loss and tracks progress,
> and a simulator that reports win rates with 95% confidence intervals and
> all-in variance reduction.

An interview explanation in four sentences: *Poker is an
imperfect-information game, so "optimal" means a Nash equilibrium: a
strategy no opponent can exploit. CFR finds one by self-play. At every
decision point it tracks how much each action would have gained
(regret), shifts probability toward high-regret actions, and the average
strategy converges to equilibrium. I restricted the game to short-stack
all-in-or-fold decisions, which makes it small enough to solve to near-zero
exploitability and verify with exact best responses. I then turned the EVs
into a trainer that scores human decisions.*

---

## References

1. Nash, J. F. (1950). Equilibrium points in n-person games. *Proceedings of the National Academy of Sciences*, 36(1), 48–49. https://doi.org/10.1073/pnas.36.1.48
2. Nash, J. F. (1951). Non-cooperative games. *Annals of Mathematics*, 54(2), 286–295. https://doi.org/10.2307/1969529
3. von Neumann, J. (1928). Zur Theorie der Gesellschaftsspiele. *Mathematische Annalen*, 100, 295–320 (the minimax theorem). https://doi.org/10.1007/BF01448847
4. Hart, S., & Mas-Colell, A. (2000). A simple adaptive procedure leading to correlated equilibrium. *Econometrica*, 68(5), 1127–1150. https://doi.org/10.1111/1468-0262.00153
5. Zinkevich, M., Johanson, M., Bowling, M., & Piccione, C. (2007). Regret minimization in games with incomplete information. *Advances in Neural Information Processing Systems 20 (NIPS 2007)*. https://papers.nips.cc/paper/3306-regret-minimization-in-games-with-incomplete-information
6. Neller, T. W., & Lanctot, M. (2013). *An Introduction to Counterfactual Regret Minimization*. Model AI Assignments, EAAI-2013. http://modelai.gettysburg.edu/2013/cfr/
7. Tammelin, O. (2014). Solving large imperfect information games using CFR+. arXiv:1407.5042. https://arxiv.org/abs/1407.5042
8. Tammelin, O., Burch, N., Johanson, M., & Bowling, M. (2015). Solving heads-up limit Texas Hold'em. *Proceedings of IJCAI 2015*. https://www.cs.ualberta.ca/~games/poker/publications/2015-ijcai-cfrplus.pdf
9. Miltersen, P. B., & Sørensen, T. B. (2007). A near-optimal strategy for a heads-up no-limit Texas Hold'em poker tournament. *Proceedings of AAMAS 2007*. https://www.ifaamas.org/Proceedings/aamas07/html/pdf/AAMAS07_0450_49c46463f25ec41a547caddd3cd39006.pdf
10. Ganzfried, S., & Sandholm, T. (2008). Computing an approximate jam/fold equilibrium for 3-player no-limit Texas Hold'em tournaments. *Proceedings of AAMAS 2008*. https://aamas.csc.liv.ac.uk/Proceedings/aamas08/proceedings/pdf/paper/AAMAS08_0313.pdf
11. Bowling, M., Burch, N., Johanson, M., & Tammelin, O. (2015). Heads-up limit hold'em poker is solved. *Science*, 347(6218), 145–149. https://doi.org/10.1126/science.1259433
12. Sklansky, D. (1999). *The Theory of Poker* (4th ed.). Two Plus Two Publishing (expected value and the Fundamental Theorem of Poker).
13. Chen, B., & Ankenman, J. (2006). *The Mathematics of Poker*. ConJelCo (jam-or-fold games, pot odds, equilibrium in poker).
14. Harville, D. A. (1973). Assigning probabilities to the outcomes of multi-entry competitions. *Journal of the American Statistical Association*, 68(342), 312–316 (basis of the Malmuth–Harville ICM). https://doi.org/10.1080/01621459.1973.10482425
15. Metropolis, N., & Ulam, S. (1949). The Monte Carlo method. *Journal of the American Statistical Association*, 44(247), 335–341. https://doi.org/10.1080/01621459.1949.10483310
16. Brown, N., & Sandholm, T. (2019). Solving imperfect-information games via discounted regret minimization. *Proceedings of AAAI 2019*. https://arxiv.org/abs/1809.04040
17. Brown, N., & Sandholm, T. (2019). Superhuman AI for multiplayer poker. *Science*, 365(6456), 885–890. https://doi.org/10.1126/science.aay2400
18. Brown, N., & Sandholm, T. (2018). Superhuman AI for heads-up no-limit poker: Libratus beats top professionals. *Science*, 359(6374), 418–424. https://doi.org/10.1126/science.aao1733
