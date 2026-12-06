"""BTC Ledger entry: per-asset moving-average trend follower with a deadband.

Reads one 15-minute candle per line on stdin (agent-fun/btc-ledger/v1), answers
exactly one decision per line on stdout: hold, or buy 33% / sell 100% of holdings.

Signal, per asset, all in exact integers (no floats touch a price):
  fast = mean of the last FAST closes, slow = mean of the last SLOW closes
  fast > slow by more than EDGE basis points  ->  buy when flat
  fast < slow by more than EDGE basis points  ->  sell all when held
  and a stop: once held, sell all when the close falls STOP_BP below the entry.

The bot keeps its own view of what it holds: an order decided on an asset's
line filled at the next candle's open only when that asset's next line closes
exactly one step later (the replay rejects it otherwise, e.g. no candle), so a
rejected order never desynchronises it. Every line is answered, even a
malformed one (hold), and it reads to end of input before exiting.
"""

import json
import sys

STEP_MS = 15 * 60_000
FAST, SLOW = 8, 48
EDGE_BP = 150
BUY_PCT = 33
STOP_BP = 300
MAX_HIST = SLOW + 1

HOLD = '{"action":"hold"}'
OUT = {
    "buy": '{"action":"buy","pct":%d}' % BUY_PCT,
    "sell": '{"action":"sell","pct":100}',
}


class Asset:
    __slots__ = ("closes", "held", "pending", "entry")

    def __init__(self):
        self.closes = []
        self.held = False
        self.pending = None  # (side, t of the line it was decided on)
        self.entry = 0


def read(line):
    """asset, t, close as ints, or None for a line we cannot use."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t, close = c.get("asset"), c.get("t"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    if not (isinstance(close, str) and close.isascii() and close.isdigit()) or len(close) > 20:
        return None
    return asset, t, int(close)


def main():
    views = {}
    for line in sys.stdin:
        r = read(line)
        if r is None:
            sys.stdout.write(HOLD + "\n")
            sys.stdout.flush()
            continue
        asset, t, close = r
        v = views.get(asset)
        if v is None:
            v = views[asset] = Asset()
        if v.pending is not None:
            if t == v.pending[1] + STEP_MS:
                v.held = v.pending[0] == "buy"
                if v.held:
                    v.entry = v.pending[2]
            v.pending = None
        v.closes.append(close)
        if len(v.closes) > MAX_HIST:
            del v.closes[0]
        out = HOLD
        if len(v.closes) > SLOW:
            sf = sum(v.closes[-FAST:])
            sl = sum(v.closes[-SLOW:])
            if v.held and v.entry and close * 10000 < v.entry * (10000 - STOP_BP):
                v.pending = ("sell", t, 0)
                out = OUT["sell"]
            elif sf * SLOW > sl * FAST * (10000 + EDGE_BP) // 10000:
                if not v.held:
                    v.pending = ("buy", t, close)
                    out = OUT["buy"]
            elif sf * SLOW < sl * FAST * (10000 - EDGE_BP) // 10000 and v.held:
                v.pending = ("sell", t, 0)
                out = OUT["sell"]
        sys.stdout.write(out + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
