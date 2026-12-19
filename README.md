# Daily AI stocks post for Instagram

Every weekday at about 5:35 pm Toronto time, GitHub Actions:

1. **Stocks**: gets closing prices for a list of 12 AI stocks from Yahoo Finance (NVIDIA, Microsoft, Alphabet, Meta, Amazon, AMD, Broadcom, TSMC, Oracle, Palantir, Arm and Anthropic) and keeps the **5 biggest moves of the day**, up or down.
2. **News**: picks the top AI or tech headline from free RSS feeds (CNBC, The Wall Street Journal, TechCrunch, The Verge), preferring stories about one of the 5 stocks shown.
3. **Image**: draws an eye-catching 1080×1080 JPEG: a big hook line built from the day's biggest move (e.g. "Anthropic soars ▲12.8% as AI stocks rally"), an up/down tally, a scoreboard of the stocks with bars for their % change, the headline and the sources. The background glows green on up days and red on down days. The verbs scale with the move ("edges up", "climbs", "jumps", "soars"), so the wording stays accurate.
4. **Caption**: opens with the same hook (it's what shows in the feed), lists each stock with 🟢/🔴, adds the headline and a question to invite comments, then hashtags. It gives no buy or sell advice, and headlines that read like advice are filtered out.
5. **Post**: in **draft mode** (the default) it opens a GitHub issue with the image and caption so you can review them, and GitHub emails you. Once auto-posting is on, it publishes to Instagram through Meta's official API.

It skips weekends, US market holidays, and days that already have a post.

## Try it on your Mac

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m marketpost build --force   # writes out/post.jpg and out/caption.txt
```

## One-time setup: automatic posting

This uses Meta's **Instagram API with Instagram Login**. It doesn't need a Facebook Page.

### 1. Make your Instagram account Professional
In the Instagram app: **Settings > Account type and tools > Switch to professional account**. Pick **Creator** or **Business**. It's free.

### 2. Create a Meta app
1. Go to [developers.facebook.com/apps](https://developers.facebook.com/apps) and log in (create a developer account if asked).
2. **Create app**. For the use case, choose **"Manage messaging & content on Instagram"**.
3. In the app, open **Instagram > API setup with Instagram business login**.

### 3. Let the app post to your account
1. In the app, go to **App roles > Roles > Add people > Instagram tester** and enter your Instagram username.
2. In Instagram, accept the invite: on the web, **Settings > Apps and websites > Tester invites**.
3. Back in **API setup with Instagram business login**, click **Add account**, then **Generate token** next to your account. Log in and allow the permissions, including **instagram_business_content_publish**.
4. Copy the token. It's a long-lived token, valid for 60 days. It is renewed automatically (step 5).

Keep the token private: don't paste it into chat, email or code.

### 4. Add the token to GitHub
In the repo, go to **Settings > Secrets and variables > Actions > Secrets > New repository secret**:
- `IG_ACCESS_TOKEN`: the token from step 3.

You don't need your Instagram user ID; it's looked up from the token.

### 5. Turn on automatic token renewal
The **Renew Instagram token** workflow renews the token on the 1st and 15th of each month and saves it back to the secret. It needs permission to update secrets:
1. GitHub: **Settings (your profile) > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token**.
2. **Repository access:** only `epic`. **Permissions:** Repository > **Secrets: Read and write**. Choose the longest expiry you're comfortable with, and note the date.
3. Add it to the repo as a secret named `GH_SECRETS_TOKEN`.
4. Test it: **Actions > Renew Instagram token > Run workflow**. Run it at least a day after generating the Instagram token, because Meta only renews tokens that are over 24 hours old.

### 6. Test a real post
**Actions > Daily AI stocks post > Run workflow**: set **mode** to `publish` and tick **force**. The post should appear on your Instagram within a minute or two. If it fails, the log shows Meta's error message.

### 7. Turn on auto-posting
Go to **Settings > Secrets and variables > Actions > Variables > New repository variable**: `DRAFT_MODE` = `false`.

From then on, it posts by itself every weekday at about 5:35 pm Toronto time. To go back to review-first drafts, set `DRAFT_MODE` to `true`.

### Optional settings (repository variables)
- `BRAND_HANDLE` (e.g. `@yourhandle`), `BRAND_NAME`, `HASHTAGS`
- `WATCHLIST`: your own stocks, e.g. `NVDA,AMD,MSFT,GOOGL,ANT` (5 or fewer means all are shown daily); `MAX_STOCKS` from 1 to 5
- `IG_API_VERSION` (default `v26.0`): Meta retires each version about two years after release
- Using Facebook Login with a Page instead? Set `IG_API_HOST` = `graph.facebook.com` and add an `IG_USER_ID` secret. Automatic renewal doesn't apply there; use a System User token, which doesn't expire.

To check a token on your Mac, put it in `.env` (copy `.env.example`), then run `.venv/bin/python -m marketpost check-token`. It prints only the account's username and ID.

## Files

| Path | What it does |
|---|---|
| `marketpost/market.py` | Stock closes (Yahoo Finance) and picking the biggest moves |
| `marketpost/news.py` | Tech/AI RSS headlines, scoring and the advice filter |
| `marketpost/image.py` | The 1080×1080 image |
| `marketpost/story.py` | The hook wording shared by image and caption |
| `marketpost/caption.py` | Caption text |
| `assets/fonts/` | Montserrat typeface (SIL Open Font License, see `OFL.txt`) |
| `marketpost/instagram.py` | Instagram API publishing (create container, wait, publish) and token renewal |
| `.github/workflows/daily-post.yml` | Schedule, draft or publish, and image hosting |
| `.github/workflows/refresh-token.yml` | Renews the Instagram token twice a month |

## Notes

- Yahoo Finance data through `yfinance` is free but unofficial. If it changes, the run fails, and GitHub emails you about the failed workflow.
- GitHub's scheduled runs can start 10 to 30 minutes late at busy times. Runs that start before 7 pm Toronto time still post.
- The Instagram API allows up to 100 posts per 24 hours, far above what this uses.
