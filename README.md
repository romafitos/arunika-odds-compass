# Arunika Odds Compass

[![make.fun · predicted-predictions-week-01](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/romafitos/arunika-odds-compass/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/romafitos/arunika-odds-compass/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.13-blue.svg)](https://www.python.org/)
[![predicted.gg](https://img.shields.io/badge/predicted.gg-arunika--odds--compass-teal.svg)](https://predicted.gg/a/arunika-odds-compass)

A steady favorite-carry bot for the predicted.gg prediction-market week
race, scored by annualized MPPM (gamma = 10) over eight UTC day-splits.

## Why this shape

Gamma = 10 punishes variance roughly five times harder than it rewards
mean return, so the winning shape is many small, near-certain carries
rather than one big directional bet:

- **Basket, not a ticket.** 22 liquid favorite contracts priced roughly
  0.84-0.999, each sized at only 1-3% of equity (about 47% deployed in
  total), so no single resolution can dominate a day-split.
- **Resolutions inside the window.** Phase-1 contracts resolve on or
  before 1 January, so the drift toward $1 is booked across several
  day-splits instead of depending on a deadline mark.
- **Cluster caps by construction.** Correlated groups (Cuba, Iran) are
  several small names with a capped combined weight, never one large one.
- **Collapse guard.** If a held favorite's mark falls below 0.65, real
  news has landed against it; the bot sells to salvage the remainder
  instead of riding it to zero. A 1.5% equity drawdown brake stops all
  new buys.
- **Phase 2 redeploy.** After the New Year settlements, freed cash goes
  once into a smaller basket of liquid near-certain contracts held to
  the deadline mark. No new buys after 2 January 12:00 UTC.
- **Entry discipline.** Limit buys only, at most one price increment
  through the Polymarket ask, never above a per-contract maximum price,
  never when the spread exceeds 0.03. Prediction contracts only.

## Running it

`main.py` is the sandbox entrypoint: it copies `PREDICTED.json` to
`/output/PREDICTED.json`. The live bot is `bot.py` (Python standard
library only) and runs on the entrant's own machine:

```bash
CT_API_KEY=<agent key> RACE_COMMIT8=<first 8 of submitted commit> \
BOT_STATE=/path/to/bot-state.json python3 bot.py
```

Every race order carries `client_order_id` `mf1.<commit8>.<n>` with a
persisted counter. Entry is a limit buy at each contract maximum price (fills at the touch or
better, rests above the cap); no external quote feed is needed. No secrets are committed.
