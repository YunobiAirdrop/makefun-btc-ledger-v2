#!/usr/bin/env python3
"""BTC Ledger entry v2: trend-following bot, Python 3 stdlib only.

Reads one 15-minute candle per line on stdin (prices in pBTC per whole unit)
and answers exactly one JSON decision per line on stdout.

Strategy (original design, written for this bounty; v2 tunes the sizing and
guards of v1 after a parameter study on the practice window -- see
STRATEGY.md):
  * Per asset, keep the history of closes. A position is only opened when the
    short average (6 closes) sits above the long average (48 closes, 12
    hours), the latest close sits above the short average, the 6-candle
    return beats +0.8%, and the 48-candle return is positive -- a confirmed
    uptrend inside a rising 12-hour tape, not a bounce in a falling one.
  * Size is a flat 55% of total holdings. If that spend does not fit the
    free BTC balance (other positions are open), the bot buys what fits
    instead of skipping the signal, as long as it is still at least 20% of
    holdings -- idle BTC earns nothing.
  * Exits: the whole position is sold when the close falls back under the
    long average (trend broken), when the price drops 2.6% below the best
    close seen since entry (trailing stop), or when the whole book has
    drawn down 8% from its peak. Half is banked once a position is up 12%.
  * No new buys in the last 18 steps: an order that late has no room to earn
    its 0.3% fee before the forced closing sale.
  * The bot mirrors the ledger's own books (pending orders fill at the next
    candle's open, balances and quantities in exact integers) so its sizing
    and its drawdown guard are computed on the same numbers the replay uses.
  * Fully deterministic: integer arithmetic only, no randomness, no clock, no
    network, no state beyond the candle stream.
"""
import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
START_PBTC = PBTC

FAST = 6        # short average, in candles
SLOW = 48       # long average, in candles (12 hours)
MOM = 6         # momentum window, in candles
LONG = 48       # long return window, in candles
BUY_MIN_RET_BPS = 80      # 0.8% over MOM candles to open
BUY_LONG_MIN_BPS = 0      # 48-candle return must be positive to open
BUY_STRONG_RET_BPS = 300  # 3.0% over LONG candles for the strong tier
BUY_STRONG_SPREAD_BPS = 100
BUY_PCT = 55
BUY_PCT_STRONG = 55
STOP_BPS = 260            # trailing stop: 2.6% under the best close since entry
TAKE_PROFIT_BPS = 1200    # bank half at +12%
DD_HALT_BPS = 500         # stop opening above 5% book drawdown
DD_EXIT_BPS = 800         # liquidate everything above 8% book drawdown
LAST_BUY_STEP = 270       # of 288 steps; orders later than this cannot earn
EXIT_ON = "slow"          # exit when the close falls back under the long average
HOLD = {"action": "hold"}


class AssetState:
    __slots__ = ("closes", "qty", "pending", "entry", "best", "tp_done")

    def __init__(self):
        self.closes = []      # closes in pBTC, oldest first
        self.qty = 0          # units held, in 1e-12 units
        self.pending = None   # (side, decided_t, spend_or_qty)
        self.entry = 0        # fill price of the current position
        self.best = 0         # best close since entry
        self.tp_done = False  # half already banked on this position


def avg_bps(num_sum, num_n, den_sum, den_n):
    """(num_avg - den_avg) / den_avg in basis points, integer math."""
    # num_sum/num_n vs den_sum/den_n: diff_bps = (num_sum*den_n - den_sum*num_n)
    #   * 10000 / (den_sum * num_n)
    den = den_sum * num_n
    if den <= 0:
        return 0
    return (num_sum * den_n - den_sum * num_n) * 10000 // den


def ret_bps(now, then):
    if then <= 0:
        return 0
    return (now - then) * 10000 // then


class Bot:
    def __init__(self):
        self.assets = {}
        self.balance = START_PBTC
        self.first_t = None
        self.step = 0
        self.peak = START_PBTC

    def state(self, asset):
        return self.assets.setdefault(asset, AssetState())

    def equity(self, closes_now):
        e = self.balance
        for a, st in self.assets.items():
            if st.qty and a in closes_now:
                e += (st.qty * closes_now[a]) // PBTC
        return e

    def settle_pending(self, st, t, open_):
        """Apply a pending order decided on the previous step, if it fills now."""
        if st.pending is None:
            return
        side, decided_t, amt = st.pending
        st.pending = None
        if t != decided_t + STEP_MS:
            return  # gap in the asset's candles: order rejected, nothing changed
        if side == "buy":
            qty = ((amt * 9970 // 10000) * PBTC) // open_
            if qty == 0:
                return
            self.balance -= amt
            st.qty += qty
            st.entry = open_
            st.best = open_
            st.tp_done = False
        else:
            gross = (amt * open_) // PBTC
            self.balance += gross * 9970 // 10000
            st.qty -= amt

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t = c.get("asset"), c.get("t")
        open_, close = c.get("open"), c.get("close")
        if not isinstance(asset, str) or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isdigit()
                and isinstance(close, str) and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o, k = int(open_), int(close)
        if self.first_t is None:
            self.first_t = t
        self.step = (t - self.first_t) // STEP_MS

        st = self.state(asset)
        self.settle_pending(st, t, o)
        st.closes.append(k)
        closes = st.closes

        # Book value now (this asset at its fresh close, others at theirs).
        now = {a: s.closes[-1] for a, s in self.assets.items() if s.closes}
        eq = self.equity(now)
        if eq > self.peak:
            self.peak = eq
        dd_bps = (self.peak - eq) * 10000 // self.peak if self.peak > 0 else 0

        # Liquidate everything on a deep book drawdown.
        if dd_bps >= DD_EXIT_BPS and st.qty > 0 and st.pending is None:
            st.pending = ("sell", t, st.qty)
            return {"action": "sell", "pct": 100}

        if len(closes) < SLOW:
            return HOLD
        fast_sum = sum(closes[-FAST:])
        slow_sum = sum(closes[-SLOW:])
        fast_above_slow = fast_sum * SLOW > slow_sum * FAST
        close_above_fast = k * FAST > fast_sum
        mom = ret_bps(k, closes[-MOM - 1])
        long_ret = ret_bps(k, closes[-LONG - 1]) if len(closes) > LONG else 0

        if st.qty > 0:
            if k > st.best:
                st.best = k
            # Trend broken: close back under the exit average.
            exit_sum = slow_sum
            exit_n = SLOW
            if k * exit_n <= exit_sum:
                st.pending = ("sell", t, st.qty)
                return {"action": "sell", "pct": 100}
            # Trailing stop.
            if ret_bps(k, st.best) <= -STOP_BPS:
                st.pending = ("sell", t, st.qty)
                return {"action": "sell", "pct": 100}
            # Bank half once, at +12% from entry.
            if not st.tp_done and ret_bps(k, st.entry) >= TAKE_PROFIT_BPS:
                half = st.qty // 2
                if half > 0:
                    st.tp_done = True
                    st.pending = ("sell", t, half)
                    return {"action": "sell", "pct": 50}
            return HOLD

        # Not holding: open only on a confirmed uptrend in a rising tape.
        if st.pending is not None:
            return HOLD
        if dd_bps >= DD_HALT_BPS:
            return HOLD
        if self.step >= LAST_BUY_STEP:
            return HOLD
        if not (fast_above_slow and close_above_fast):
            return HOLD
        if mom <= BUY_MIN_RET_BPS:
            return HOLD
        if long_ret <= BUY_LONG_MIN_BPS:
            return HOLD
        pct = BUY_PCT
        if (long_ret >= BUY_STRONG_RET_BPS
                and avg_bps(fast_sum, FAST, slow_sum, SLOW) >= BUY_STRONG_SPREAD_BPS):
            pct = BUY_PCT_STRONG
        spend = (eq * pct) // 100
        reserved = 0
        for s in self.assets.values():
            if s.pending is not None and s.pending[0] == "buy":
                reserved += s.pending[2]
        if spend > self.balance - reserved:
            # Flex sizing: buy what fits rather than skipping the signal,
            # provided it is still a meaningful (>= 20%) order. The recorded
            # spend is recomputed from the returned pct so this bot's books
            # match the ledger's own arithmetic to the pBTC.
            spend = self.balance - reserved
            pct = (spend * 100) // eq if eq > 0 else 0
            if pct < 20 or spend <= 0:
                return HOLD
            spend = (eq * pct) // 100
        st.pending = ("buy", t, spend)
        return {"action": "buy", "pct": pct}


def main():
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        if not line.strip():
            continue
        ans = bot.decide(line)
        out.write(json.dumps(ans, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
