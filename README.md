# BTC Ledger — Trade 14 Assets, Keep the Most BTC

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![Rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YunobiAirdrop/makefun-btc-ledger-v2/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![Reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YunobiAirdrop/makefun-btc-ledger-v2/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for the [make.fun](https://make.fun) bounty
[BTC Ledger — Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4):
a trend-following bot that trades ETH, SOL and RAY against BTC on 15-minute
candles. It opens only on a confirmed multi-hour uptrend inside a rising
12-hour tape (6-candle average above the 48-candle average, close above the
short average, 6-candle return above +0.8%, 48-candle return positive),
sizes 55% of total holdings (flexed down to the free balance when other
positions are open), and exits when the close falls back under the 48-candle
average, on a 2.6% trailing stop, or on an 8% book drawdown. This is the v2
tuning of the strategy: larger size on a broad plateau, a positive-tape
regime guard, a tighter trailing stop, and flex sizing — see
[STRATEGY.md](STRATEGY.md) for the evidence behind each change.

## Local grade (practice window, 2026-12-01 → 2026-12-04)

- Score: **1.0556 BTC** (v1: 1.0527)
- Final BTC: **1.0791 BTC** (v1: 1.0736)
- Worst drawdown: **2.18%** (v1: 1.95%)
- Trades: **8**, deterministic across runs (864/864 decisions identical)

## Run it

```sh
python3 main.py
```

`main.py` (Python 3.13, standard library only) reads one JSON candle per line
on stdin and answers exactly one JSON decision per line on stdout. See
[STRATEGY.md](STRATEGY.md) for how it decides.
