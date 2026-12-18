---
title: "Reinforcement Learning for Trading - Evidence and Pitfalls"
type: method
tags: [reinforcement-learning, policy, simulation, overfitting]
evidence_grade: U
status: educational
available_from: 2026-12-18
sources:
  - https://arxiv.org/pdf/1403.2229
  - https://www.risk.net/journal-risk/2161150/optimal-execution-portfolio-transactions
related: ["[[Machine Learning in Trading - Labels, Leakage and Evidence]]", "[[Slippage, Queue Position and Fill Modelling]]", "[[Probability of Backtest Overfitting and CSCV]]", "[[Martingale and Averaging Down Dangers]]"]
testable_hypothesis: "Train an RL agent on synthetic driftless data with realistic costs; the only correct learned policy is to not trade, and any other outcome reveals a simulator flaw the agent has learned to exploit."
---

# Reinforcement Learning for Trading - Evidence and Pitfalls

## Definition

**Reinforcement learning (RL)** trains an agent to choose actions (enter, exit, hold, size) in an environment so as to maximise cumulative reward. In trading the environment is a market simulator and the reward is usually profit net of costs, sometimes penalised for risk.

## In simple English

Instead of telling the computer what the right answer was, you let it "play" the market simulator over and over, rewarding it when it makes money. It gradually learns a playbook. The danger is that it learns to beat the *simulator*, quirks and bugs included, not the market.

## Mathematical definition

A Markov decision process `(S, A, P, R, gamma)`: state `s_t` (features and current position), action `a_t`, reward `r_t` (for example change in equity minus costs), policy `pi(a | s)`, objective `maximise E[ sum gamma^t x r_t ]`.

## How to recognise it

Training curves of episode reward; a policy network; an environment with a `step` function.

## What it may indicate

Evidence status, stated plainly:

- The most defensible financial application of RL in the literature seen here is **optimal execution** (how to split a given order over time), where the problem is well posed. One arXiv paper found in this session is titled "A reinforcement learning extension to the Almgren-Chriss model for optimal trade execution" (its content was not read).
- An often-cited early paper on RL for trading decisions (Moody and Saffell, "Learning to trade via direct reinforcement", 2001) could **not** be verified in this session (UNVERIFIED).
- No peer-reviewed evidence was read in this session that RL agents earn persistent out-of-sample profits from directional intraday trading after realistic costs. Hence grade U.

## When it fails

- **Simulator exploitation.** The agent will find any optimistic assumption: fills at the touch, no slippage on stops, look-ahead in features, favourable same-bar resolution. RL is the most efficient bug-finder a simulator will ever meet.
- **Sample inefficiency.** RL needs vastly more experience than supervised learning; replaying the same few hundred sessions is memorisation.
- **Reward shaping.** Rewards based on win rate or unrealised profit teach holding losers or martingale-like behaviour.
- **Non-stationarity** breaks the Markov assumption.
- **Evaluation.** Many training runs and seeds, with the best reported, is multiple testing.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

Constrain the action space so that risk rules (maximum size, mandatory stop, planned 3:1 minimum, daily loss limit) are enforced by the environment, not learned.

## Risk implications

Do not use RL until (a) the simulator has passed adversarial tests on synthetic data, and (b) a simple supervised baseline exists to compare against.

## Evidence and sources

See above; this note is graded U because its central empirical question (does RL work for this purpose?) could not be answered from sources read.

## Experimental results

No project experiments yet.

## Open questions

- Is there enough data for RL at all at about 0.3 trades per session? Probably not for end-to-end policies; possibly for execution-timing sub-problems once tick data exists.
