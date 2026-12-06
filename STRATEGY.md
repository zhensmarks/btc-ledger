# Strategy

A per-asset moving-average trend follower with a deadband and a stop, on the
BTC-quoted 15-minute candles the replay sends.

- Per asset, keep the last 49 closes (exact integers, pBTC per unit).
- fast = mean of the last 8 closes, slow = mean of the last 48.
- fast above slow by more than 150 basis points and flat: buy 33% of holdings.
- fast below slow by the same margin and held: sell the whole position.
- While held: sell everything when the close falls 300 bp below the entry.
- Otherwise hold. Every order fills at the next candle's open, so the bot only
  marks itself held once that next candle actually arrives; a rejected order
  leaves its view unchanged and it never desynchronises from the replay.

All comparisons are integer cross-multiplications (sum_fast * slow vs
sum_slow * fast), so no float ever touches a price. The bot reads to end of
input and answers every line, malformed ones included (hold).
