# Monte Carlo simulation

Two Monte Carlo tools complement the solver. The **equity calculator** answers
"how often does this hand win?". The **session simulator** answers "what do my
results actually look like over 1,000 hands, given my edge?". Both are in the
command line (`equity`, `sessions`) and the web trainer's *Monte Carlo lab*.
Terms in bold are defined in [GLOSSARY.md](GLOSSARY.md). References are at the end.

## 1. Monte Carlo in one paragraph

A **Monte Carlo method** estimates a quantity by averaging many random samples
of it [1, 2]. If each sample X has mean μ and standard deviation σ, the
average of n samples has standard deviation σ/√n (the **standard error**). By the
**central limit theorem** it is approximately normal, so the 95% confidence
interval is the average ± 1.96·σ/√n. Accuracy improves as 1/√n:
four times the samples halves the error. Every Monte Carlo number in this
project is reported with its interval.

## 2. Equity calculator

```
python -m gtotrainer equity AhKh QsQd
python -m gtotrainer equity AhKh "QQ+,AJs+" --board Th9h2c
python -m gtotrainer equity AsKd 7c7d Th9h --board Kh
```

Each player is a specific hand or a **range** in standard notation (`QQ+`,
`AJs+`, `77-55`, `A5s-A2s`, `AK` for suited and offsuit, `any`). Two to nine
players are supported, with or without a board.

**Method.** Each sample:
1. deals each player a random combo from their range. Samples where two
   players share a card are rejected, which applies **card removal** exactly;
2. deals the rest of the board from the unseen cards;
3. scores every hand with the vectorised evaluator. The best hand gets the pot,
   and ties split it.

A player's equity is the average share, and its standard error is the sample
standard deviation of the shares ÷ √n (at most 0.5/√n). With the default 100,000
samples the 95% interval is about ±0.3 percentage points.

**Exact enumeration.** When every player holds one specific hand and at most
2 million board completions remain, the calculator scores every possible board.
The answer is then exact, with no sampling error. Preflop heads-up has
C(48,5) = 1,712,304 boards, which takes about 4 seconds:

```
Player                         Equity      Win     Tie
AhKh                           46.21%   46.02%   0.39%
QsQd                           53.79%   53.59%   0.39%
(exact enumeration of 1,712,304 boards)
```

Ranges are sampled by Monte Carlo:

```
Player                         Equity      Win     Tie    ±95%
AhKh                           62.60%   57.89%   9.41%   0.28%
QQ+,AJs+                       37.40%   32.70%   9.41%   0.28%
(Monte Carlo, 100,000 samples)
```

Three-way pots work the same way (on a one-card board, 148,995 completions are enumerated):

```
Player                         Equity      Win     Tie
AsKd                           58.84%   58.81%   0.08%
7c7d                           12.28%   12.25%   0.08%
Th9h                           28.88%   28.86%   0.08%
(exact enumeration of 148,995 boards)
```

The tests check that the exact enumeration reproduces the known AhKh vs QsQd
value (46.2%) and that a forced Monte Carlo run lands within 4 standard
errors of the exact answer.

## 3. Session simulator

A positive win rate does not mean you win every session. Push/fold poker has a
large **variance**: every all-in moves ten big blinds. The session simulator
measures how much short-term results swing:

```
python -m gtotrainer sessions                          # GTO vs a table of calling stations, 1,000-hand sessions
python -m gtotrainer sessions --vs nit --session-hands 5000
```

**Method: bootstrap resampling.**

1. Simulate a large base sample of real hands (default 40,000) with real
   cards at the chosen table, the button rotating every hand.
2. Cut the hero's results into **orbits** of N consecutive hands (one in every
   seat), so each block keeps positions balanced.
3. Build thousands of independent sessions by drawing orbits at random with
   replacement. This is the **bootstrap** [3], here a block bootstrap [4]:
   the empirical distribution of real results stands in for the unknown true one.
4. Shift every result by a constant so its mean equals the all-in-adjusted
   win rate, the lower-noise estimate of the true edge. The realistic spread is kept.

For each session it records the final result and the **maximum drawdown**,
the largest fall from a high point to a later low.

```
Hero: GTO  |  Opponents: Calling station (GTO shoves, calls top 45%)
Win rate (from 40,000 simulated hands): +11.06 bb/100, standard deviation 362 bb/100 hands (3.62 bb/hand)

5,000 bootstrap sessions of 1,000 hands:
  Average result            +114.1 bb   (theory: +110.6)
  5% / 25% / median          -76.0 / +35.7 / +114.2 bb
  75% / 95%                 +191.8 / +302.5 bb
  Sessions that lose         16.0%
  Median worst downswing      86.8 bb   (worst 5%: 173.6 bb)
  Normal approximation of P(losing session): 16.7%
Hands needed before a 95% confidence interval excludes zero: about 4,119
```

```
Hero: GTO  |  Opponents: Nit (shoves top 8%, calls top 5%)
Win rate (from 40,000 simulated hands): +8.47 bb/100, standard deviation 222 bb/100 hands (2.22 bb/hand)

3,000 bootstrap sessions of 5,000 hands:
  Average result            +426.4 bb   (theory: +423.7)
  5% / 25% / median         +172.4 / +319.9 / +428.9 bb
  75% / 95%                 +530.6 / +676.4 bb
  Sessions that lose          0.3%
  Median worst downswing      87.2 bb   (worst 5%: 156.4 bb)
  Normal approximation of P(losing session): 0.4%
Hands needed before a 95% confidence interval excludes zero: about 2,648
```

**What this shows**

* A real edge of +11 bb/100 against calling stations still loses about one
  1,000-hand session in six. A 90-bb downswing inside a winning session is
  normal.
* The bootstrap agrees with the **normal approximation**
  P(loss) ≈ Φ(−μ·√n / σ), where μ is the win rate per hand, σ the standard
  deviation per hand and n the number of hands. Both give about 16–17% here, which
  cross-checks the method.
* **Hands needed to prove a win rate.** The 95% interval excludes zero once
  1.96·σ/√n < μ, that is n > (1.96·σ/μ)². With σ = 3.6 bb/hand and
  μ = 0.11 bb/hand that is about 4,100 hands. Halve the edge and you need four
  times as many hands.
* Against nits (+8.5 bb/100 with lower variance), 5,000-hand sessions almost
  never lose (0.3%).

**Why this matters for training.** Judge decisions by EV, not by results.
The trainer grades each decision by EV lost and shows all-in-adjusted results
alongside real ones for exactly this reason.

## 4. Checking the solver with simulation: the bunching effect

The solver ignores the cards held by players who folded earlier (ALGORITHM.md §12).
`verify` measures what that costs. It deals complete hands with real cards and keeps
only deals where the action reaches the hero in the requested spot. That means
everyone before the hero folded with their actual cards, using the GTO strategy.
It then forces the hero's shove or call, lets the bots behind act, and averages the
hero's all-in-adjusted result:

```
python -m gtotrainer verify --position SB --hand Q7o
python -m gtotrainer verify --position BB --vs SB --hand K9o
```

Heads-up, with no folded players, simulation and solver agree within error
(this is a unit test). At an 8-handed table, 10 bb, 20,000 deals per spot:

```
UTG open           AJo  shove solver  +0.049  simulated  +0.013 ± 0.035  diff -0.036  (agrees)
UTG open           66   shove solver  +0.009  simulated  -0.040 ± 0.042  diff -0.049  (agrees)
HJ open            A9o  shove solver  +0.028  simulated  -0.038 ± 0.035  diff -0.066  (differs)
CO open            K9s  shove solver  +0.088  simulated  -0.005 ± 0.030  diff -0.093  (differs)
BTN open           K5s  shove solver  +0.000  simulated  -0.071 ± 0.030  diff -0.072  (differs)
BTN open           A2o  shove solver  +0.142  simulated  +0.075 ± 0.033  diff -0.066  (differs)
SB open            Q7o  shove solver  -0.491  simulated  -0.606 ± 0.031  diff -0.116  (differs)
SB open            K2o  shove solver  -0.380  simulated  -0.457 ± 0.031  diff -0.077  (differs)
BB vs SB           K9o  call  solver  +0.360  simulated  +0.257 ± 0.043  diff -0.103  (differs)
BB vs BTN          A9o  call  solver  +0.638  simulated  +0.611 ± 0.044  diff -0.027  (agrees)
BB vs UTG          88   call  solver  -0.400  simulated  -0.385 ± 0.052  diff +0.015  (agrees)
SB vs CO           A8o  call  solver  -0.364  simulated  -0.381 ± 0.043  diff -0.017  (agrees)
```

**What this shows.** Players who fold tend to hold low cards. That leaves more
aces and broadway cards in the hands still to act, a known effect called **card
bunching**. So after several folds, the players behind you are slightly stronger
than a random deal, and late-position shoves are worth about 0.05–0.12 bb less
than the model says. Early-position spots and calls against early shoves are barely
affected. Practical takeaway: at a full table, trim the weakest hands from the
late-position shoving ranges (e.g. SB Q7o, which is marginal in the model,
loses about 0.1 bb here). The simulation itself uses the same no-overcall rule as
the solver, so the difference isolates bunching.

### Feeding the simulation back into the solver

`--bunching` (on `chart`, `play`, `verify`, `sessions`, `exploit`) removes this
approximation by Monte Carlo:

1. Solve the plain model.
2. Deal 2 million random hands. Weight each deal by the probability that every
   seat before the opener folds its actual cards under the current strategy
   (**importance weighting**, so no deal is thrown away). From the weighted deals
   estimate, for each sub-game and seat, how much more or less likely each hand class
   is than in a fresh deck: r[i] = P(class i | earlier folds) / P(class i).
   For example, after six folds the SB holds AA about 1.4 times as often as normal.
3. Re-solve with each seat's hand distribution reweighted by r, which shifts the
   probabilities toward the cards the folders didn't take.
4. Repeat steps 2–3 once more, so the weights match the strategies they produce.

The weights are a rank-one (per-seat) correction. They capture how folds change each
seat's own hand, not the smaller correlation between the opener's and caller's hands.
With `--bunching`, the shoving ranges tighten where it matters
(`python -m gtotrainer chart --bunching`: SB 58.4% → 54.8%, HJ 19.5% → 18.2%,
UTG unchanged), and the same verification now agrees in 11 of 12 spots:

```
UTG open           AJo  shove solver  +0.050  simulated  +0.015 ± 0.035  diff -0.036  (agrees)
UTG open           66   shove solver  +0.008  simulated  -0.033 ± 0.042  diff -0.042  (agrees)
HJ open            A9o  shove solver  -0.018  simulated  -0.028 ± 0.035  diff -0.009  (agrees)
CO open            K9s  shove solver  +0.088  simulated  +0.056 ± 0.030  diff -0.032  (agrees)
BTN open           K5s  shove solver  -0.030  simulated  -0.010 ± 0.030  diff +0.021  (agrees)
BTN open           A2o  shove solver  +0.103  simulated  +0.074 ± 0.033  diff -0.029  (agrees)
SB open            Q7o  shove solver  -0.552  simulated  -0.561 ± 0.031  diff -0.009  (agrees)
SB open            K2o  shove solver  -0.456  simulated  -0.435 ± 0.032  diff +0.021  (agrees)
BB vs SB           K9o  call  solver  +0.048  simulated  +0.114 ± 0.043  diff +0.066  (differs)
BB vs BTN          A9o  call  solver  +0.583  simulated  +0.621 ± 0.044  diff +0.038  (agrees)
BB vs UTG          88   call  solver  -0.401  simulated  -0.379 ± 0.052  diff +0.022  (agrees)
SB vs CO           A8o  call  solver  -0.500  simulated  -0.464 ± 0.043  diff +0.036  (agrees)
```

The remaining gap (BB vs SB K9o) is the opener–caller correlation the rank-one
weights leave out.

## 5. In the web trainer

The *Monte Carlo lab* section runs the same simulations in the browser:

* **Session simulator:** pick your strategy and the field's, then run 20–200
  sessions. Each session is drawn as a grey line, with the expected result as
  a dashed red line. It reports the win rate, the share of losing sessions,
  the 5% / median / 95% results, the median downswing and the hands needed to
  prove the win rate. The browser simulates each session from scratch instead of
  bootstrapping, which is slower but needs no base sample.
* **Equity calculator:** up to three players, hands or ranges, optional board,
  50,000 samples with ± intervals.

## References

1. Metropolis, N., & Ulam, S. (1949). The Monte Carlo method. *Journal of the American Statistical Association*, 44(247), 335–341. https://doi.org/10.1080/01621459.1949.10483310
2. Robert, C. P., & Casella, G. (2004). *Monte Carlo Statistical Methods* (2nd ed.). Springer. https://doi.org/10.1007/978-1-4757-4145-2
3. Efron, B. (1979). Bootstrap methods: another look at the jackknife. *The Annals of Statistics*, 7(1), 1–26. https://doi.org/10.1214/aos/1176344552
4. Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *The Annals of Statistics*, 17(3), 1217–1241. https://doi.org/10.1214/aos/1176347265
