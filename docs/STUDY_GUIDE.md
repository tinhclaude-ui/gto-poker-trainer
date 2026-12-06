# Study guide: learning GTO push/fold

A practical plan for using this project to learn short-stack play. Every table
below is generated from the solver (8-handed, no ante, chip EV). Regenerate any
of them with `python -m gtotrainer chart --position <seat> [--vs <seat>] --stack <S>`.
Terms are defined in [GLOSSARY.md](GLOSSARY.md).

## How to read range notation

`22+` = every pair. `A7s+` = A7s, A8s … AKs. `K9o+` = K9o, KTo … KQo.
`A5s-A2s` = A5s, A4s, A3s, A2s. Hands played at least half the time are listed.

## Lesson 1: Position is everything

The fewer players left behind you, the less likely someone has a hand that beats
yours, so the wider you can shove. Learn the opening ranges first.

<!-- open-tables -->
#### 5 bb, folded to you: shove these

| Seat | % of hands | Range |
|---|---|---|
| UTG | 18.4% | 22+, A3s+, K9s+, QTs+, J9s+, T9s, A9o+, KJo+ |
| UTG+1 | 20.9% | 22+, A2s+, K9s+, Q9s+, J9s+, T9s, A7o+, KJo+ |
| LJ | 24.6% | 22+, A2s+, K9s+, Q9s+, J9s+, T9s, 98s, A5o+, KTo+, QJo |
| HJ | 29.9% | 22+, A2s+, K7s+, Q9s+, J9s+, T8s+, 98s, A2o+, KTo+, QTo+, JTo |
| CO | 32.6% | 22+, A2s+, K5s+, Q8s+, J8s+, T8s+, 98s, 87s, A2o+, K9o+, QTo+, JTo |
| BTN | 40.7% | 22+, A2s+, K2s+, Q5s+, J7s+, T7s+, 97s+, 87s, 76s, A2o+, K5o+, Q9o+, J9o+ |
| SB | 71.6% | 22+, A2s+, K2s+, Q2s+, J2s+, T2s+, 94s+, 84s+, 74s+, 64s+, 53s+, 43s, A2o+, K2o+, Q2o+, J3o+, T6o+, 97o+, 86o+, 76o |

#### 10 bb, folded to you: shove these

| Seat | % of hands | Range |
|---|---|---|
| UTG | 10.8% | 66+, A9s+, KTs+, QTs+, JTs, AJo+, KQo |
| UTG+1 | 13.0% | 55+, A8s+, K9s+, Q9s+, J9s+, T9s, AJo+, KQo |
| LJ | 15.3% | 44+, A7s+, A5s, K9s+, Q9s+, J9s+, T9s, ATo+, KQo |
| HJ | 19.5% | 22+, A4s+, K9s+, Q9s+, J9s+, T9s, 98s, A9o+, KJo+, QJo |
| CO | 24.9% | 22+, A2s+, K9s+, Q9s+, J8s+, T8s+, 98s, 87s, A7o+, A5o, KJo+, QJo, JTo |
| BTN | 32.5% | 22+, A2s+, K5s+, Q8s+, J8s+, T7s+, 97s+, 86s+, 76s, A2o+, KTo+, QTo+, JTo |
| SB | 58.4% | 22+, A2s+, K2s+, Q2s+, J3s+, T4s+, 95s+, 84s+, 74s+, 64s+, 53s+, 43s, A2o+, K2o+, Q7o+, J8o+, T8o+, 97o+, 87o, 76o |

#### 15 bb, folded to you: shove these

| Seat | % of hands | Range |
|---|---|---|
| UTG | 7.2% | TT+, ATs+, A5s-A3s, KJs+, QJs, AQo+ |
| UTG+1 | 9.0% | 88+, 66, ATs+, A5s-A4s, KTs+, QTs+, JTs, AQo+ |
| LJ | 10.6% | 55+, A9s+, A5s, KTs+, QTs+, JTs, AJo+ |
| HJ | 13.8% | 44+, A8s+, K9s+, Q9s+, J9s+, T9s, AJo+, KQo |
| CO | 18.6% | 22+, A4s+, K9s+, Q9s+, J9s+, T9s, 98s, ATo+, KJo+, QJo |
| BTN | 26.6% | 22+, A2s+, K9s+, K7s, Q9s+, J8s+, T8s+, 98s, 87s, A7o+, A5o, KTo+, QTo+, JTo |
| SB | 45.7% | 22+, A2s+, K2s+, Q4s+, J6s+, T6s+, 96s+, 85s+, 75s+, 64s+, 54s, A2o+, K6o+, Q9o+, J9o+, T8o+, 98o |

<!-- /open-tables -->

**What to notice**

* At 10 bb the shoving range roughly triples from UTG (11%) to the button (33%),
  and the small blind, with only one player left to act, shoves about 58%.
* Shallower stacks mean wider ranges. At 5 bb the blinds are 30% of your stack,
  so fold equity is worth more than a slightly better hand.
* Suited hands and connectors appear before offsuit hands of the same rank because
  they have more equity when called.
* Boundary hands are nearly indifferent: their EV for shoving and folding is within a
  few hundredths of a big blind. Isolated gaps such as `88+, 66` at 15 bb UTG+1
  are within the Monte Carlo noise (see ALGORITHM.md §12). Treat the edges as
  mixed, not as hard rules.

Drill: `python -m gtotrainer play --focus open`, or the **Range quiz** in the web
trainer. Try to get each seat to under 0.003 bb EV lost per spot.

## Lesson 2: Calling needs a stronger hand than shoving

The shover gets fold equity. The caller doesn't: you only win at showdown. So
calling ranges are much tighter than shoving ranges, and they depend on *who*
shoved.

<!-- call-tables -->
#### 10 bb, big blind facing a shove: call these

| Shover | % of hands | BB calls with |
|---|---|---|
| UTG | 6.2% | 77+, AJs+, AQo+ |
| UTG+1 | 8.3% | 66+, ATs+, KQs, AJo+ |
| LJ | 10.0% | 55+, A9s+, KQs, ATo+ |
| HJ | 13.1% | 44+, A7s+, KJs+, A9o+, KQo |
| CO | 16.9% | 33+, A4s+, KTs+, QJs, A8o+, KJo+ |
| BTN | 24.1% | 22+, A2s+, K9s+, QTs+, JTs, A4o+, KTo+, QJo |
| SB | 37.3% | 22+, A2s+, K2s+, Q7s+, J8s+, T9s, A2o+, K5o+, Q9o+, JTo |

#### 10 bb, small blind facing a shove: call these

| Shover | % of hands | SB calls with |
|---|---|---|
| UTG | 5.9% | 88+, AJs+, AQo+ |
| UTG+1 | 7.8% | 77+, ATs+, KQs, AJo+ |
| LJ | 8.4% | 66+, ATs+, KQs, AJo+ |
| HJ | 11.9% | 44+, A8s+, KJs+, ATo+, KQo |
| CO | 15.0% | 33+, A7s+, A5s, KTs+, A8o+, KQo |
| BTN | 19.4% | 33+, A2s+, KTs+, QJs, A6o+, KJo+ |

<!-- /call-tables -->

**What to notice**

* Against an early-position shove only premiums are calls: 77+, AJs+, AQo+
  against UTG.
* The big blind calls wider than other seats because 1 bb is already in the pot
  (better pot odds) and nobody is left behind to wake up with a hand.
* Work out the pot odds yourself every time. In the BB facing a 10 bb SB shove you
  call 9 to win 20, so you need 45% equity. `python -m gtotrainer ev --position BB --vs SB --hand K9o`
  shows the full calculation.

Drill: `python -m gtotrainer play --focus call`.

## Lesson 3: Fix your biggest leaks first

After a few sessions run `python -m gtotrainer stats`. It lists the seat, hand
and action that cost you the most EV. Then run
`python -m gtotrainer play --focus leaks`, which deals more of the spots you get
wrong. In the web trainer, choose **Drill: My leaks**. The simulator shows
which leaks cost the most at a GTO table (docs/RESULTS.md): calling too
wide (about −21 bb/100) and shoving too wide (about −13 bb/100) are far more
expensive than playing a little too tight (about −3.5 bb/100).

## Lesson 4: Read the math, not just the answer

Every graded decision shows:

1. **Pot odds**: the equity you need.
2. **Your equity against their range**, with blockers.
3. **Fold equity**: how often everyone folds when you shove.
4. **EV of each action**: the probability-weighted sum.

You have learned a spot when you can predict the grade before you see it.

## Lesson 5: When to leave GTO

GTO is the strategy that can't be exploited. Against a known leak you can earn more:

```
python -m gtotrainer exploit --vs station   # opponents call too wide: value-shove wider early
python -m gtotrainer exploit --vs nit       # opponents fold too much: steal wider, call tighter
```

Adjust only when you have real evidence about the opponent. Otherwise stay close to GTO.

## Suggested routine (20 minutes a day)

| Minutes | Activity |
|---|---|
| 5 | Range quiz: one seat's shoving range and one BB calling range |
| 10 | `play --hands 30` (or the web trainer) with `--focus leaks` |
| 5 | `stats`: check that EV lost per decision is trending down |

A reasonable target is under 0.05 bb lost per decision and more than 90% of decisions
GTO-consistent.
