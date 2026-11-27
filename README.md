# EVEDEX X alerts

Free 24/7 poller: every 15 minutes it checks the official [@EVEDEX](https://x.com/EVEDEX) RSS feed and sends new posts to Telegram.

Data source: `https://fxtwitter.com/EVEDEX/feed.xml` (official account posts and some reposts, not every mention of EVEDEX).

## Setup

1. Create a public GitHub repo, for example `RichardKizlo/evedex-x-alerts`.
2. Add these repository secrets (Settings → Secrets and variables → Actions):
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
3. Push this project to the repo’s default branch.
4. Run the **EVEDEX alerts** workflow once with “Run workflow”. After that, the `*/15` cron keeps it going. GitHub cron can be a few minutes late.

The first run sends at most the 3 latest posts, then records the rest as already seen. Later runs only send new posts. Seen IDs are stored in `state.json` and committed back by the workflow (`contents: write`).

## Local test

```bash
export TELEGRAM_BOT_TOKEN="..."
export TELEGRAM_CHAT_ID="..."
python3 poll.py
```

`chat_id.txt` is local-only and must not be committed.
