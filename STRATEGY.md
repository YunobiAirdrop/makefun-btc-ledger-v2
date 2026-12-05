# BTC Ledger — Strategy (v2)

Entry for the make.fun bounty
[BTC Ledger — Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4):
a trend-following bot that trades ETH, SOL and RAY against BTC on 15-minute
candles, aiming to finish with more BTC than it started while keeping its
worst drawdown shallow. Score = final BTC × (1 − worst drawdown).

## What v2 changes over v1, and why

v1 (final 1.0736 BTC, drawdown 1.95%, score 1.0527 on the practice window)
left money on the table in three ways, each fixed with a change that is a
plateau, not a spike, in a parameter study run against the practice window
plus stressed variants of it (inverted prices, half windows, overlapping
sub-windows):

1. **Size 33–40% → a flat 55%.** The trend filter is selective (a handful of
   entries per window), so when a confirmed trend appears, a third of the
   book is too little exposure. Sizes from 50% to 60% all land within a few
   ten-thousandths of each other on the practice score; 55% is the middle of
   that plateau and keeps the practice drawdown at 2.18%.
2. **Regime guard: the 48-candle return must be positive to open.** v1 could
   buy a short-term bounce inside a falling 12-hour tape. The guard costs
   nothing on the practice window (no v1 entry is blocked by it), and on an
   inverted (falling) replay of the window at the same 50% size it lifts
   the final BTC from 0.9702 to 0.9739, cuts the worst drawdown from 3.33%
   to 2.77%, and skips two counter-trend round-trips — bounces in a falling
   tape are no longer bought.
3. **Trailing stop 4% → 2.6%.** Every value in 2.5–2.75% behaves identically
   on the practice window; 2.6% sits mid-plateau. It trims the one position
   that round-tripped through a deep dip before recovering.
4. **Flex sizing.** When the full 55% spend does not fit the free BTC
   balance because other positions are open, v1 skipped the signal. v2 buys
   what fits (still ≥ 20% of holdings, the ledger's minimum), with the
   recorded spend recomputed from the returned percent so the bot's books
   match the ledger's arithmetic exactly. Idle BTC earns nothing; a smaller
   fill in a confirmed trend beats a skipped one.

Alternatives that were tested and rejected on the same evidence: Donchian
breakout entries (worse on every window variant — breakout buys local tops
in this choppy tape), pyramiding into winners (the add consumed the balance
the next asset's entry needed), dip-buying inside uptrends, faster entry
averages, and momentum thresholds below 0.8% (more whipsaw round-trips than
the extra trend they caught was worth).

## The idea

Crypto trends persist for hours but 15-minute candles are mostly noise, and
every round trip costs 0.6% in fees. So the bot trades rarely and only on a
confirmed multi-hour uptrend inside a rising tape, then rides it with a slow
exit. On the practice window (2026-12-01 → 2026-12-04) this makes 8 trades
and finishes at 1.0791 BTC with a 2.18% worst drawdown (local score
1.0556 BTC), up from v1's 1.0736 / 1.95% / 1.0527.

## Entry (per asset, independent)

A position is opened only when all of these hold:

1. **Trend:** the 6-candle average close sits above the 48-candle average
   close (12 hours) — the short trend is above the long trend.
2. **Price confirms:** the latest close sits above the 6-candle average.
3. **Momentum:** the 6-candle return is above +0.8% — the move is real, not
   a flat drift.
4. **Regime:** the 48-candle return is positive — the 12-hour tape itself
   is rising.
5. **Risk budget allows it:** the book is less than 5% below its equity peak.

Size is 55% of total holdings, flexed down to the free BTC balance when
other positions are open (never below the 20% order minimum).

No new buys are opened in the last 18 steps of the window: an order that
late has no room to earn back its 0.3% fee before the forced closing sale.

## Exit (per asset)

The whole position is sold when any of these fires:

- **Trend broken:** the close falls back to or below the 48-candle average.
- **Trailing stop:** the close drops 2.6% below the best close seen since
  entry.
- **Book drawdown:** total holdings fall 8% below their peak — everything
  is liquidated, asset by asset, as their lines arrive.

Half of a position is banked once it is up 12% from its fill price.

## Bookkeeping

The bot mirrors the ledger's own arithmetic in exact integers (all
comparisons are integer cross-multiplications, no floats): pending orders
are settled at the next candle's open, balances and quantities are tracked
in pBTC / 1e-12 units, and the 0.3% fee is applied on fills. Total holdings
are recomputed on every line from the balance plus each position at its
latest close, so sizing and the drawdown guard use the same numbers the
replay uses.

## Robustness

- Deterministic: integer math only, no randomness, no clock, no network, no
  state beyond the candle stream. Two runs on the same candles give
  byte-identical decisions (verified: 864/864 on the practice window).
- Stress-tested on transformed copies of the practice window: inverted
  prices (a falling tape: score 0.9476, worst drawdown 2.74%, vs v1's
  0.9583 / 2.22% — the v2 book gives back a little more in a crash because
  of the larger size, but stays shallow), the flat first half (0.9827), and
  overlapping sub-windows — the strategy stays within a few percent of its
  starting BTC whenever there is no uptrend to ride, because the trend and
  regime filters keep it mostly in BTC.
- A malformed or unreadable line is answered `hold`, so the bot never
  breaks lockstep with the replay.
