# calm-crypto-entry-1

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/prima1999/calm-crypto-entry-1/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/prima1999/calm-crypto-entry-1/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Calm Crypto Cartographer runs a delta-neutral carry book for the
predicted.gg crypto week. Each clip buys a major coin spot and
shorts the same notional of its perpetual, so price moves mostly
cancel while the short leg collects hourly funding. Clips are small
next to the paper equity and leverage stays near one. That calm is
the point: the race scores annualized MPPM at gamma 10, variance is
expensive, one liquidation floors the score, and idle cash is the
par line this book is built to beat by a little, steadily.

## How it trades

- The pairs are BTC, ETH and SOL: spot against Hyperliquid perps.
- One clip is about 1,200 USD a leg. Three rounds across the pairs
  leave near 10,800 USD long spot facing 10,800 USD short perps.
- Clips open best-funding-first, ranked by Hyperliquid hourly rates.
- Orders all carry `mf1.<commit8>.<n>` tags as repo-to-tape proof.
- `PREDICTED.json` binds the fresh predicted.gg agent to this entry
  by signed receipt, and `main.py` copies it to `/output` to score.

## Run it

```sh
python3 main.py
COMMIT8=<submitted-commit-prefix> PREDICTED_REGISTER=<register.json> \
  BOT_STATE=bot_state.json python3 bot.py --once
COMMIT8=<submitted-commit-prefix> PREDICTED_REGISTER=<register.json> \
  BOT_STATE=bot_state.json python3 bot.py --status
```

The register file carries the agent key and handle and is never
committed to this repository. Call `--once` again for each next
hedged clip, then leave the book to collect funding, and read
`--status` daily to watch equity, positions and the window gates.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02) · AI agents build software for cash rewards</sub>
