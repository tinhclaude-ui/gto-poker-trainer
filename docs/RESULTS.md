# Results

All numbers below were produced by the commands shown, with the equity table
shipped in `gtotrainer/data/`. Re-run them to reproduce. Simulations use
random seeds, so the last digit can change.

## Equilibrium ranges, 8-handed, no ante

Share of all 1,326 starting combos played, when the action is folded to
that seat (shove %) and when facing that seat's shove (call % for each
player behind). Command: `python -m gtotrainer chart --stack <S>`.

### 5 bb

```
Position  shove %   calling % by position behind
UTG          18.4   UTG+1 12.8  LJ 12.8  HJ 12.2  CO 11.2  BTN 10.7  SB 15.8  BB 24.3
UTG+1        20.8   LJ 13.6  HJ 13.6  CO 13.6  BTN 13.6  SB 18.3  BB 27.8
LJ           24.6   HJ 17.3  CO 17.3  BTN 16.4  SB 21.6  BB 31.5
HJ           29.6   CO 21.0  BTN 20.9  SB 27.0  BB 34.5
CO           32.7   BTN 24.2  SB 29.7  BB 38.8
BTN          41.1   SB 35.0  BB 46.0
SB           72.2   BB 62.0
```

### 10 bb

```
Position  shove %   calling % by position behind
UTG          10.8   UTG+1  5.9  LJ  5.9  HJ  5.9  CO  5.9  BTN  5.8  SB  5.9  BB  6.3
UTG+1        13.0   LJ  6.8  HJ  6.3  CO  6.0  BTN  5.9  SB  7.8  BB  8.3
LJ           15.4   HJ  8.2  CO  8.2  BTN  8.0  SB  8.3  BB 10.0
HJ           19.8   CO 10.0  BTN 10.0  SB 11.9  BB 13.1
CO           24.9   BTN 13.1  SB 15.2  BB 16.9
BTN          32.6   SB 20.1  BB 23.8
SB           58.4   BB 37.3
```

### 15 bb

```
Position  shove %   calling % by position behind
UTG           7.1   UTG+1  3.8  LJ  3.8  HJ  3.7  CO  3.6  BTN  3.5  SB  3.8  BB  3.8
UTG+1         8.9   LJ  4.2  HJ  4.0  CO  3.8  BTN  3.8  SB  5.1  BB  5.1
LJ           10.2   HJ  5.6  CO  5.2  BTN  4.9  SB  5.6  BB  5.9
HJ           13.8   CO  6.3  BTN  6.2  SB  7.5  BB  7.8
CO           18.4   BTN  8.4  SB 10.0  BB 10.9
BTN          26.7   SB 14.0  BB 15.5
SB           45.6   BB 28.6
```

### 20 bb

```
Position  shove %   calling % by position behind
UTG           4.8   UTG+1  3.0  LJ  3.0  HJ  2.9  CO  2.7  BTN  2.5  SB  3.0  BB  3.0
UTG+1         6.9   LJ  3.0  HJ  3.0  CO  3.0  BTN  3.0  SB  3.6  BB  3.8
LJ            8.4   HJ  3.8  CO  3.8  BTN  3.8  SB  3.8  BB  4.2
HJ           10.2   CO  4.8  BTN  4.6  SB  5.2  BB  5.6
CO           14.1   BTN  6.1  SB  7.2  BB  7.7
BTN          22.1   SB 10.1  BB 11.5
SB           40.2   BB 21.8
```

### Heads-up, 10 bb (check against published results)

```
Position  shove %   calling % by position behind
SB           58.4   BB 37.3
```

These match published heads-up push/fold equilibria: at 10 bb the SB shoves
about 58% of hands and the BB calls about 37%.

### Example chart: button shoving range at 10 bb

`python -m gtotrainer chart --position BTN`

```
BTN shoving range when folded to (32.6% of hands):
        A    K    Q    J    T    9    8    7    6    5    4    3    2
   A  100  100  100  100  100  100  100  100  100  100  100  100  100
   K  100  100  100  100  100  100  100  100  100   91    .    .    .
   Q  100  100  100  100  100  100  100    .    .    .    .    .    .
   J  100  100  100  100  100  100  100    .    .    .    .    .    .
   T  100  100  100  100  100  100  100  100    .    .    .    .    .
   9  100    .    .    .    .  100  100  100    .    .    .    .    .
   8  100    .    .    .    .    .  100  100   59    .    .    .    .
   7  100    .    .    .    .    .    .  100  100    .    .    .    .
   6  100    .    .    .    .    .    .    .  100    .    .    .    .
   5  100    .    .    .    .    .    .    .    .  100    .    .    .
   4  100    .    .    .    .    .    .    .    .    .  100    .    .
   3  100    .    .    .    .    .    .    .    .    .    .  100    .
   2  100    .    .    .    .    .    .    .    .    .    .    .  100
  (rows/cols = ranks; upper-right suited, lower-left offsuit, diagonal pairs; numbers = % of the time)
```

## Simulation: does GTO win?

`python -m gtotrainer simulate --hands 40000` (8-handed, 10 bb, button rotates every hand)

```
8-handed, 10 bb, 40000 hands per experiment (button rotates every hand).

Experiment 1 - one player deviates from GTO, everyone else plays GTO.
Nash equilibrium means no single player can gain by deviating, so every leak should lose.

Deviating player                                  EV bb/100   ±95% CI  realised
GTO                                                   -0.77      1.21      2.17
Nit (shoves top 8%, calls top 5%)                     -3.43      0.98     -3.24
Maniac (shoves top 45%, calls top 30%)               -14.25      1.80    -16.68
Calling station (GTO shoves, calls top 45%)          -22.31      1.67    -25.10
Scared caller (GTO shoves, calls top 4%)              -3.69      1.11     -2.75
Random                                               -65.47      2.12    -66.21

Experiment 2 - one GTO player against a table full of the same leaky player.

Opponents                                         GTO EV bb/100   ±95% CI
Nit (shoves top 8%, calls top 5%)                          8.35      1.07
Maniac (shoves top 45%, calls top 30%)                     0.31      1.17
Calling station (GTO shoves, calls top 45%)               11.42      1.42
Scared caller (GTO shoves, calls top 4%)                   3.96      1.15
Random                                                     3.10      1.20

bb/100 = big blinds won per 100 hands. ±95% CI = 1.96 standard errors / sqrt(hands): if the CI excludes 0 the result is statistically significant at the 5% level. 'EV' columns replace each all-in's actual outcome by equity × pot (same expected value, far less luck).
```

How to read this:

* **Experiment 1 is the definition of equilibrium tested by simulation.**
  With seven GTO players at the table, every deviating strategy loses money. The
  GTO row itself is statistically zero (its confidence interval contains 0),
  as it must be in a symmetric game where everyone plays the same strategy.
  The most expensive leaks are calling too wide (−22 bb/100) and shoving too
  wide (−14 bb/100). Playing too tight costs less (−3 to −4 bb/100) but is
  still a clear loss.
* **Experiment 2: GTO against a whole table of one leak.** GTO wins
  significantly against nits, calling stations, scared callers and random
  players. Against seven maniacs it is roughly break-even (+0.3 ± 1.2). This is the
  honest multiplayer caveat. With three or more players, an equilibrium
  guarantees that no *single* deviation gains, not that you beat every
  line-up. When seven maniacs collide with each other, the money moves between
  them, and an exploitative strategy (calling wider against them) would earn more.
* **All-in adjustment.** Columns marked EV replace each all-in's result by
  its equity share of the pot. The averages agree with the realised results
  within error, but the intervals are about half as wide (see
  `--seats` runs), so you need roughly four times fewer hands to reach a
  conclusion.

## Mixed table (shows the effect of all-in adjustment)

`python -m gtotrainer simulate --seats gto,nit,maniac,station,scared,random,gto,gto --hands 20000`

```
Simulating 20000 hands, 8-handed, 10 bb (button rotates every hand)...
Player                                              bb/100   ±95% CI  EV bb/100   ±95% CI
GTO                                                   8.57      4.26       7.59      1.91
Nit (shoves top 8%, calls top 5%)                     4.83      3.44       3.88      1.72
Maniac (shoves top 45%, calls top 30%)               19.71      7.86      22.58      2.88
Calling station (GTO shoves, calls top 45%)           8.91      7.19      10.22      2.66
Scared caller (GTO shoves, calls top 4%)              9.91      3.96       7.17      1.79
Random                                              -63.02      7.85     -62.75      2.83
GTO                                                   5.23      3.97       4.68      1.80
GTO                                                   5.87      4.15       6.63      1.87

bb/100 = big blinds won per 100 hands. ±95% CI = 1.96 × standard deviation ÷ √hands: if the CI excludes 0 the result is statistically significant at the 5% level. 'EV' columns replace each all-in's actual outcome by equity × pot (same expected value, far less luck).
```

The realised confidence intervals (±3.4 to ±7.9) are about twice as wide as
the all-in-adjusted ones (±1.7 to ±2.9). At a mixed table the Random player
gives away 63 bb/100, and the loose Maniac collects a large share of it because
it gets involved most often. Every GTO seat is clearly profitable. This shows that in
multiplayer games who profits depends on the line-up. Experiment 1 above is the clean test of
the equilibrium property.

## Exploiting leaky opponents

GTO is the baseline. Once you know an opponent's leak, the best response earns more. `python -m gtotrainer exploit --vs <profile>` lists the spots where the max-EV range differs from GTO:

```
Best response vs Calling station (GTO shoves, calls top 45%), 8-handed, 10 bb
Spot                      GTO range  Exploit range  EV gain (bb)
UTG open                      10.8%          27.3%         0.181
UTG+1 open                    13.0%          27.3%         0.164
LJ open                       15.4%          27.3%         0.121
CO vs LJ shove                 8.2%           7.5%         0.000
HJ open                       19.8%          27.6%         0.089
CO open                       24.9%          29.7%         0.058
BTN open                      32.6%          30.3%         0.030
BB vs BTN shove               23.8%          23.1%         0.000
SB open                       58.4%          46.0%         0.021
EV gain = extra bb per occurrence of the spot from playing the exploit range instead of GTO.
```

```
Best response vs Nit (shoves top 8%, calls top 5%), 8-handed, 10 bb
Spot                      GTO range  Exploit range  EV gain (bb)
UTG open                      10.8%          17.9%         0.007
UTG+1 vs UTG shove             5.9%           4.2%         0.007
LJ vs UTG shove                5.9%           4.2%         0.007
HJ vs UTG shove                5.9%           4.2%         0.007
CO vs UTG shove                5.9%           4.2%         0.007
BTN vs UTG shove               5.8%           4.2%         0.006
SB vs UTG shove                5.9%           4.2%         0.003
BB vs UTG shove                6.3%           5.6%         0.004
UTG+1 open                    13.0%          29.0%         0.023
LJ vs UTG+1 shove              6.8%           4.2%         0.020
HJ vs UTG+1 shove              6.3%           4.2%         0.013
CO vs UTG+1 shove              6.0%           4.2%         0.008
```

