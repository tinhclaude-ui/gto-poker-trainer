# Glossary

Terms used in the code, the trainer and [ALGORITHM.md](ALGORITHM.md),
grouped by subject. Bracketed numbers refer to the references in ALGORITHM.md.

## Poker

| Term | Meaning |
|---|---|
| **No-Limit Texas Hold'em (NLHE)** | Each player gets two private cards (hole cards); five shared board cards are dealt (flop 3, turn 1, river 1); best five-card hand from the seven wins. "No-limit" means a player may bet everything at any time. |
| **Big blind (bb)** | The larger forced bet. All amounts here are measured in big blinds, so results don't depend on the stakes. |
| **Small blind (SB)** | Forced bet of half a big blind, posted by the player left of the button. |
| **Ante** | Small forced bet posted by every player (common in tournaments). Optional here (`--ante`). |
| **Dead money** | Chips already in the pot from blinds and antes that belong to no live hand. What a shove wins when everyone folds. |
| **Effective stack** | The smaller of two players' stacks: the most either can win from the other in an all-in. The bigger stack keeps the excess. |
| **Position / seat names** | Order of action before the flop at 8-handed: UTG ("under the gun", first to act), UTG+1, LJ (lojack), HJ (hijack), CO (cutoff), BTN (button, dealer), SB, BB. Later position = more information and fewer players left to act. |
| **Heads-up (HU)** | Two players. Pre-flop the SB is also the button and acts first. |
| **Effective stack** | The smaller of the stacks involved, which is the most that can be won or lost. Here all stacks are equal. |
| **Shove / jam / push** | Go all-in. |
| **Push/fold (jam-or-fold)** | Simplified strategy for short stacks: the only options are all-in or fold [9, 10, 13]. |
| **Open / opener** | The first player to put chips in voluntarily. |
| **Call** | Match the all-in. |
| **Overcall** | Call after someone else has already called. Not modelled here. |
| **Showdown** | Revealing hands after all cards are dealt to decide the winner. |
| **Split pot / chop** | Tie: the pot is shared. |
| **Hole cards** | A player's two private cards. |
| **Combo** | One specific two-card hand, e.g. A♠K♥. There are 1,326. |
| **Hand class** | Combos that are equivalent before the flop: pairs (77), suited (AKs), offsuit (AKo). There are 169. |
| **Range** | The set of hands (with frequencies) a player takes an action with, e.g. "UTG shoves 10.8% of hands". |
| **Range chart / grid** | 13×13 table of all classes: pairs on the diagonal, suited above it, offsuit below. |
| **Blocker / card removal** | Holding a card makes it less likely the opponent has hands containing that card (e.g. holding an ace halves the AA combos they can have). |
| **Card bunching** | Players who fold tend to hold low cards, so the players left to act are slightly more likely to hold strong ones. Measured in MONTE_CARLO.md §4. |
| **Fold equity** | The value gained when opponents fold to your bet. The reason weak hands can be profitable shoves. |
| **Pot odds** | Price of a call relative to the final pot: call ÷ (final pot). It is the minimum equity a call needs to break even. |
| **bb/100** | Big blinds won per 100 hands, the standard win-rate unit. |
| **mbb/hand** | Milli-big-blinds per hand (1/1000 bb). The unit for exploitability. |
| **Leak** | A systematic mistake that loses money over time. |
| **Nit / maniac / calling station** | Player types: too tight / too aggressive / calls too much. Used as test opponents. |
| **ICM (Independent Chip Model)** | Converts tournament chip stacks into prize-money equity [14]: P(1st) = your share of the chips, then the lower places are filled the same way. Enabled with `--icm`. See ICM.md. |
| **Risk premium (ICM)** | The extra equity, beyond pot odds, that a call needs in a tournament because busting costs more prize money than doubling up gains. |
| **bb-equivalent** | Prize equity expressed in big blinds: share of the prize pool × total chips − starting stack. Equals chip EV when the winner takes all. |
| **Backward induction** | Solving a sequential game from the last decision back to the first, using each later solution as the value of reaching it. Used for ICM sub-games. |
| **Chip EV (cEV)** | Expected value measured in chips rather than money. |

## Probability and statistics

| Term | Meaning |
|---|---|
| **Probability** | A number from 0 to 1 giving how likely an event is. For equally likely outcomes it is favourable ÷ total, e.g. P(AA) = 6/1326. |
| **Combinations C(n, k)** | Number of ways to choose k items from n ignoring order: n! / (k!(n−k)!). C(52,2) = 1,326. |
| **Conditional probability** | Probability of A given that B happened, P(A ∣ B). Used for "opponent's hand given my hand" (blockers). |
| **Equity** | Your share of the pot if all cards are dealt: P(win) + ½ P(tie). |
| **Expected value (EV)** | Probability-weighted average outcome, Σ P(outcome) × payoff [12]. Every decision here is graded by EV in bb. |
| **EV loss** | EV of the best action minus EV of the chosen action. Measures decision quality without the luck of the cards. |
| **Monte Carlo simulation** | Estimating a quantity by averaging many random samples [15]. Used for equities. |
| **Sample mean / standard deviation** | Average of samples and the typical spread around it. |
| **Standard error** | Standard deviation of an estimate: s/√n. Shrinks as samples grow. |
| **Central limit theorem** | Averages of many independent samples are approximately normally distributed. Justifies the confidence intervals. |
| **95% confidence interval** | Mean ± 1.96 standard errors. If it excludes 0, the result is statistically significant at the 5% level. |
| **Variance** | Square of the standard deviation. In poker, the short-term luck that hides true win rates. |
| **Variance reduction / all-in adjustment** | Replacing a random outcome by its expected value (equity × pot) keeps the mean but removes board luck, so fewer hands are needed. |
| **Exact enumeration** | Scoring every possible remaining board instead of sampling. Gives an answer with no sampling error when the number of boards is small enough. |
| **Bootstrap** | Estimating a distribution by resampling observed data with replacement [Efron 1979]. Used to build simulated sessions from real simulated hands. |
| **Block bootstrap** | Bootstrap that resamples consecutive blocks (here one orbit of the table) to keep structure within each block. |
| **Normal approximation** | Treating a sum of many independent results as normally distributed (central limit theorem), e.g. P(losing session) ≈ Φ(−μ√n/σ). |
| **Drawdown / downswing** | The largest fall in cumulative results from a high point to a later low. |
| **Sample size to prove a win rate** | Hands needed before the 95% confidence interval excludes zero: n > (1.96 σ / μ)². |
| **Statistical significance** | When a result is unlikely to be explained by chance alone under the stated model. |

## Game theory and algorithms

| Term | Meaning |
|---|---|
| **Game theory** | Mathematics of strategic decisions among interacting players. |
| **Extensive-form game** | A game described as a tree of decisions and chance events. |
| **Imperfect information** | Players don't see everything (opponents' cards). Decisions depend on information sets, not exact states. |
| **Information set** | All game states a player can't tell apart. Here, (position, action so far, my hand class). |
| **Strategy (pure / mixed)** | Rule for choosing actions: pure always picks one action; mixed randomises with given probabilities. |
| **Best response** | The strategy that maximises EV against fixed opponent strategies. |
| **Nash equilibrium** | Strategy profile where nobody gains by changing only their own strategy [1, 2]. |
| **Zero-sum game** | One player's gain equals the others' total loss. Poker without rake is zero-sum. |
| **Minimax theorem** | In two-player zero-sum games, equilibrium strategies guarantee the game's value against any opponent [3]. |
| **GTO (game-theory optimal)** | Poker term for playing an equilibrium strategy. Unexploitable heads-up, but not adapted to an opponent. |
| **Exploitative strategy** | Deviating from GTO to target a specific opponent's leaks. Earns more against that opponent but can itself be exploited. |
| **Indifference** | At equilibrium, hands that are mixed have exactly equal EV for each action they mix between. |
| **Regret** | How much better an action would have done than the strategy actually played. |
| **Regret matching** | Play each action in proportion to its positive accumulated regret [4]. |
| **Counterfactual value** | EV of an action at an information set, weighted by the probability that opponents and chance play to reach it [5]. |
| **CFR (counterfactual regret minimisation)** | Runs regret matching at every information set with counterfactual values. The average strategy converges to equilibrium in two-player zero-sum games [5, 6]. |
| **CFR+** | CFR with regrets floored at 0 (regret matching+), alternating player updates and linearly weighted averaging. Much faster in practice [7, 8]. |
| **Average strategy** | The strategy averaged over iterations. The average, not the latest iteration, converges in CFR. |
| **Exploitability / NashConv** | Total EV players could gain by switching to best responses. 0 means exact equilibrium. |
| **Convergence** | Exploitability approaching 0 as iterations increase. |
| **Abstraction** | Simplifying a game so it can be solved: here, push/fold actions and 169 hand classes. |
| **Sub-game** | Independent part of the game, here "folded to position p". The model's assumptions make sub-games separable. |
| **Vectorisation** | Running the same arithmetic on whole arrays at once (numpy) instead of Python loops. |
| **Bit mask** | Integer whose bits mark which ranks are present. Used by the hand evaluator to find straights and flushes quickly. |
