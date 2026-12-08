# Results

All numbers below were produced by `python scripts/make_docs.py` with the equity table shipped in
`gtotrainer/data/`. Simulations use fixed seeds and are reproducible.

## Equilibrium ranges, 8-handed, no ante

Share of all 1,326 starting combos played when the action is folded to that seat (shove %)
and when facing that seat's shove (call % for each player behind).
Command: `python -m gtotrainer chart --stack <S>`.

### 5 bb

```
Position  shove %   calling % by position behind
UTG          18.4   UTG+1 12.8  LJ 12.8  HJ 11.8  CO 11.6  BTN 10.7  SB 15.8  BB 24.2
UTG+1        20.9   LJ 13.6  HJ 13.6  CO 13.6  BTN 13.6  SB 18.3  BB 28.0
LJ           24.6   HJ 18.2  CO 17.3  BTN 17.0  SB 21.6  BB 31.5
HJ           29.9   CO 21.0  BTN 21.0  SB 27.3  BB 34.8
CO           32.6   BTN 24.2  SB 29.7  BB 38.8
BTN          40.7   SB 34.4  BB 45.7
SB           71.6   BB 61.8
```

### 10 bb

```
Position  shove %   calling % by position behind
UTG          10.8   UTG+1  5.9  LJ  5.9  HJ  5.9  CO  5.9  BTN  5.9  SB  5.9  BB  6.2
UTG+1        13.0   LJ  7.1  HJ  6.3  CO  6.1  BTN  5.9  SB  7.8  BB  8.3
LJ           15.3   HJ  8.1  CO  8.1  BTN  8.0  SB  8.4  BB 10.0
HJ           19.5   CO 10.0  BTN 10.0  SB 11.9  BB 13.1
CO           24.9   BTN 13.1  SB 15.0  BB 16.9
BTN          32.5   SB 19.4  BB 24.1
SB           58.4   BB 37.3
```

### 15 bb

```
Position  shove %   calling % by position behind
UTG           7.2   UTG+1  3.8  LJ  3.7  HJ  3.7  CO  3.6  BTN  3.5  SB  3.8  BB  3.9
UTG+1         9.0   LJ  4.3  HJ  4.0  CO  3.8  BTN  3.8  SB  5.1  BB  5.1
LJ           10.6   HJ  5.6  CO  5.3  BTN  5.1  SB  5.6  BB  5.6
HJ           13.8   CO  6.3  BTN  6.2  SB  7.6  BB  7.8
CO           18.6   BTN  8.4  SB 10.0  BB 10.9
BTN          26.6   SB 14.0  BB 15.7
SB           45.7   BB 28.6
```

### 20 bb

```
Position  shove %   calling % by position behind
UTG           4.8   UTG+1  3.0  LJ  3.0  HJ  3.0  CO  2.7  BTN  2.5  SB  3.0  BB  3.0
UTG+1         6.9   LJ  3.0  HJ  3.0  CO  3.0  BTN  3.0  SB  3.7  BB  3.8
LJ            8.4   HJ  3.8  CO  3.8  BTN  3.8  SB  3.8  BB  4.2
HJ           10.3   CO  4.9  BTN  4.7  SB  5.3  BB  5.6
CO           14.1   BTN  6.1  SB  7.2  BB  7.7
BTN          22.0   SB 10.2  BB 11.5
SB           40.2   BB 21.7
```

### Heads-up, 10 bb

```
Position  shove %   calling % by position behind
SB           58.4   BB 37.3
```

At 10 bb heads-up the SB shoves 58.4% and the BB calls 37.3%, consistent with widely published heads-up push/fold charts.

### Example chart: button shoving range at 10 bb

`python -m gtotrainer chart --position BTN`

```
BTN shoving range when folded to (32.5% of hands):
        A    K    Q    J    T    9    8    7    6    5    4    3    2
   A  100  100  100  100  100  100  100  100  100  100  100  100  100
   K  100  100  100  100  100  100  100  100  100   83    .    .    .
   Q  100  100  100  100  100  100  100    .    .    .    .    .    .
   J  100  100  100  100  100  100  100    .    .    .    .    .    .
   T  100  100  100  100  100  100  100  100    .    .    .    .    .
   9  100    .    .    .    .  100  100  100    .    .    .    .    .
   8  100    .    .    .    .    .  100  100   54    .    .    .    .
   7  100    .    .    .    .    .    .  100  100    .    .    .    .
   6  100    .    .    .    .    .    .    .  100    .    .    .    .
   5  100    .    .    .    .    .    .    .    .  100    .    .    .
   4  100    .    .    .    .    .    .    .    .    .  100    .    .
   3  100    .    .    .    .    .    .    .    .    .    .  100    .
   2  100    .    .    .    .    .    .    .    .    .    .    .  100
  (rows/cols = ranks; upper-right suited, lower-left offsuit, diagonal pairs; numbers = % of the time)
Notation: 22+, A2s+, K5s+, Q8s+, J8s+, T7s+, 97s+, 86s+, 76s, A2o+, KTo+, QTo+, JTo
```

## Simulation: does GTO win?

`python -m gtotrainer simulate --hands 40000` (8-handed, 10 bb, button rotates every hand)

```
8-handed, 10 bb, 40000 hands per experiment (button rotates every hand).

Experiment 1 - one player deviates from GTO, everyone else plays GTO.
Nash equilibrium means no single player can gain by deviating, so every leak should lose.

Deviating player                                  EV bb/100   ±95% CI  realised
GTO                                                    0.15      1.21      0.97
Nit (shoves top 8%, calls top 5%)                     -3.71      1.00     -3.49
Maniac (shoves top 45%, calls top 30%)               -13.32      1.80    -13.96
Calling station (GTO shoves, calls top 45%)          -21.19      1.67    -26.20
Scared caller (GTO shoves, calls top 4%)              -3.26      1.09     -2.44
Random                                               -64.95      2.12    -69.71

Experiment 2 - one GTO player against a table full of the same leaky player.

Opponents                                         GTO EV bb/100   ±95% CI
Nit (shoves top 8%, calls top 5%)                          8.47      1.06
Maniac (shoves top 45%, calls top 30%)                     0.34      1.17
Calling station (GTO shoves, calls top 45%)               11.06      1.41
Scared caller (GTO shoves, calls top 4%)                   4.15      1.14
Random                                                     3.14      1.20

bb/100 = big blinds won per 100 hands. ±95% CI = 1.96 × standard deviation ÷ √hands: if the CI excludes 0 the result is statistically significant at the 5% level. 'EV' columns replace each all-in's actual outcome by equity × pot (same expected value, far less luck).
```

How to read this:

* **Experiment 1 tests the definition of equilibrium by simulation.** With seven GTO players at
  the table, every deviating strategy loses. The GTO row itself is statistically zero (its
  interval contains 0), as it must be when everyone plays the same strategy in a symmetric game.
  The most expensive leaks are calling too wide (-21 bb/100) and shoving
  too wide (-13 bb/100). Playing too tight costs less, but it still clearly loses.
* **Experiment 2: GTO against a whole table of one leak.** GTO wins clearly against nits,
  calling stations, scared callers and random players. Against seven maniacs it is about
  break-even. This is the honest multiplayer caveat: with three or more players an equilibrium
  guarantees that no *single* deviation gains, not that you beat every line-up. Maniacs mostly
  collide with each other, and an exploitative strategy (`exploit --vs maniac`) would earn more.
* **All-in adjustment.** The EV columns replace each all-in's result by its equity share of the
  pot. They agree with the realised results within error but have much narrower intervals (see
  the mixed table below), so far fewer hands are needed to reach a conclusion.

## Mixed table (shows the effect of all-in adjustment)

`python -m gtotrainer simulate --seats gto,nit,maniac,station,scared,random,gto,gto --hands 20000`

```
Simulating 20000 hands, 8-handed, 10 bb (button rotates every hand)...
Player                                              bb/100   ±95% CI  EV bb/100   ±95% CI
GTO                                                   7.62      4.29       7.91      1.91
Nit (shoves top 8%, calls top 5%)                     5.78      3.41       3.89      1.70
Maniac (shoves top 45%, calls top 30%)               21.50      7.86      23.10      2.88
Calling station (GTO shoves, calls top 45%)           4.08      7.17       9.16      2.65
Scared caller (GTO shoves, calls top 4%)              8.13      3.92       6.83      1.77
Random                                              -58.79      7.83     -62.72      2.81
GTO                                                   5.35      3.98       4.95      1.78
GTO                                                   6.34      4.15       6.88      1.88

bb/100 = big blinds won per 100 hands. ±95% CI = 1.96 × standard deviation ÷ √hands: if the CI excludes 0 the result is statistically significant at the 5% level. 'EV' columns replace each all-in's actual outcome by equity × pot (same expected value, far less luck).
```

The realised confidence intervals are about twice as wide as the all-in-adjusted ones. At a mixed
table the Random player gives chips away, and the loose Maniac collects a large share of them because
it gets involved most often. Who profits in a multiplayer game depends on the line-up.
Experiment 1 above is the clean test of the equilibrium property.

## Exploiting leaky opponents

GTO is the baseline. Once you know an opponent's leak, the best response earns more.
`python -m gtotrainer exploit --vs <profile>` lists the spots where the max-EV range differs from GTO:

```
Best response vs Calling station (GTO shoves, calls top 45%), 8-handed, 10 bb
Spot                      GTO range  Exploit range  EV gain (bb)
UTG open                      10.8%          27.3%         0.180
UTG+1 open                    13.0%          27.3%         0.164
LJ open                       15.3%          27.3%         0.121
CO vs LJ shove                 8.1%           7.5%         0.000
HJ open                       19.5%          27.6%         0.085
SB vs HJ shove                11.9%          11.3%         0.000
CO open                       24.9%          29.7%         0.057
BTN open                      32.5%          30.3%         0.030
BB vs BTN shove               24.1%          23.1%         0.000
SB open                       58.4%          46.0%         0.021
EV gain = extra bb per occurrence of the spot from playing the exploit range instead of GTO.
```

```
Best response vs Nit (shoves top 8%, calls top 5%), 8-handed, 10 bb
Spot                      GTO range  Exploit range  EV gain (bb)
UTG open                      10.8%          18.3%         0.007
UTG+1 vs UTG shove             5.9%           4.2%         0.007
LJ vs UTG shove                5.9%           4.2%         0.007
HJ vs UTG shove                5.9%           4.2%         0.007
CO vs UTG shove                5.9%           4.2%         0.007
BTN vs UTG shove               5.9%           4.2%         0.007
SB vs UTG shove                5.9%           4.2%         0.003
BB vs UTG shove                6.2%           5.6%         0.004
UTG+1 open                    13.0%          29.0%         0.024
LJ vs UTG+1 shove              7.1%           4.2%         0.026
HJ vs UTG+1 shove              6.3%           4.2%         0.012
CO vs UTG+1 shove              6.1%           4.2%         0.009
```

