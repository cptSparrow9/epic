# Daily AI stocks post for Instagram

Every weekday at about 5:35 pm Toronto time, GitHub Actions:

1. **Stocks**: gets closing prices for a list of 12 AI stocks from Yahoo Finance (NVIDIA, Microsoft, Alphabet, Meta, Amazon, AMD, Broadcom, TSMC, Oracle, Palantir, Arm and Anthropic) and keeps the **5 biggest moves of the day**, up or down.
2. **News**: picks the top AI or tech headline from free RSS feeds (CNBC, The Wall Street Journal, TechCrunch, The Verge), preferring stories about one of the 5 stocks shown.
3. **Image**: draws an eye-catching 1080×1080 JPEG: a big hook line built from the day's biggest move (e.g. "Anthropic soars ▲12.8% as AI stocks rally"), an up/down tally, a scoreboard of the stocks with bars for their % change, the headline and the sources. The background glows green on up days and red on down days. The verbs scale with the move ("edges up", "climbs", "jumps", "soars"), so the wording stays accurate.
4. **Caption**: opens with the same hook (it's what shows in the feed), lists each stock with 🟢/🔴, adds the headline and a question to invite comments, then hashtags. It gives no buy or sell advice, and headlines that read like advice are filtered out.
5. **Post**: in **draft mode** (the default) it opens a GitHub issue with the image and caption so you can review them, and GitHub emails you. Once auto-posting is on, it publishes to Instagram through the official Graph API.

It skips weekends, US market holidays, and days that already have a post.

## Try it on your Mac

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m marketpost build --force   # writes out/post.jpg and out/caption.txt
```

## One-time setup

### 1. Instagram and Meta

1. In the Instagram app, switch your account to **Professional** (Business or Creator).
2. Link it to a **Facebook Page** (Instagram: Settings > Accounts Center, or Page settings > Linked accounts).
3. At [developers.facebook.com](https://developers.facebook.com/apps), create an app (type **Business**) and add the **Instagram** product, using the *Facebook Login* option.
4. Get an access token with these permissions: `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`.
   - **Best:** in Meta Business Suite, create a **System User**, give it your Page and Instagram account, and generate a token for it. This kind of token doesn't expire.
   - **Quick:** use the Graph API Explorer, then swap the token for a long-lived one. These last 60 days, so you'll need to renew it.
5. Find your Instagram user ID: in the Graph API Explorer, run
   `me/accounts?fields=instagram_business_account{id,username}`
   and copy the `instagram_business_account.id`.

Keep the token private. Don't paste it into chat or commit it.

### 2. GitHub

1. Create a **public** repository and push this folder to it. Instagram downloads the image from a public URL, so the images on the `post-images` branch must be publicly readable. The repo holds no secrets: the token stays in GitHub Secrets.
2. Go to **Settings > Secrets and variables > Actions**:
   - **Secrets:** `IG_USER_ID` and `IG_ACCESS_TOKEN`.
   - **Variables (optional):** `BRAND_NAME`, `BRAND_HANDLE` (e.g. `@yourhandle`), `HASHTAGS`.
     - `WATCHLIST`: your own stock list, comma-separated Yahoo Finance symbols, e.g. `NVDA,AMD,MSFT,GOOGL,ANT`. A name can follow a colon (`NVDA:NVIDIA`). With 5 or fewer stocks, all of them are shown every day.
     - `MAX_STOCKS`: how many stocks to show, from 1 to 5 (default 5). Set `IG_API_HOST` to `graph.instagram.com` only if your token comes from *Instagram Login* rather than Facebook Login.
3. Go to **Actions > Daily AI stocks post > Run workflow** for a test run (tick *force*). A draft issue should appear under **Issues**.

To check the token on your Mac, copy `.env.example` to `.env`, fill it in, and run `.venv/bin/python -m marketpost check-token`. It prints only the account's username.

### 3. Turn on auto-posting

When you're happy with the drafts, add the repository variable **`DRAFT_MODE` = `false`**. To return to drafts, delete it or set it to `true`.

To post one day by hand, run the workflow with mode **publish**.

## Files

| Path | What it does |
|---|---|
| `marketpost/market.py` | Stock closes (Yahoo Finance) and picking the biggest moves |
| `marketpost/news.py` | Tech/AI RSS headlines, scoring and the advice filter |
| `marketpost/image.py` | The 1080×1080 image |
| `marketpost/story.py` | The hook wording shared by image and caption |
| `marketpost/caption.py` | Caption text |
| `assets/fonts/` | Montserrat typeface (SIL Open Font License, see `OFL.txt`) |
| `marketpost/instagram.py` | Graph API publishing (create container, wait, publish) |
| `.github/workflows/daily-post.yml` | Schedule, draft or publish, and image hosting |

## Notes

- Yahoo Finance data through `yfinance` is free but unofficial. If it changes, the run fails, and GitHub emails you about the failed workflow.
- GitHub's scheduled runs can start 10 to 30 minutes late at busy times. Runs that start before 7 pm Toronto time still post.
- The Instagram API allows up to 100 posts per 24 hours, far above what this uses.
