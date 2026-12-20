# Daily AI stocks post for Instagram

Every day at about 5:35 pm Toronto time, GitHub Actions:

1. **Stocks**: gets closing prices for a list of 12 AI stocks from Yahoo Finance (NVIDIA, Microsoft, Alphabet, Meta, Amazon, AMD, Broadcom, TSMC, Oracle, Palantir, Arm and Anthropic) and keeps the **5 biggest moves**, up or down:
   - **Mon–Fri:** today's moves (daily close)
   - **Saturday:** the past 5 trading days (week in review)
   - **Sunday:** the past 21 trading days (month in review)
   - **Weekday market holiday:** week in review
2. **News**: picks the top AI or tech headline from free RSS feeds (CNBC, The Wall Street Journal, TechCrunch, The Verge), preferring stories about one of the 5 stocks shown.
3. **Image**: draws an eye-catching 1080×1080 JPEG: a big hook line built from the day's biggest move (e.g. "Anthropic soars ▲12.8% as AI stocks rally"), an up/down tally, a scoreboard of the stocks with bars for their % change, the headline and the sources. The background glows green on up days and red on down days. The verbs scale with the move ("edges up", "climbs", "jumps", "soars"), so the wording stays accurate.
4. **Reel**: renders a 13-second vertical video (1080×1920) of the same post: the hook with the % counting up, the bars growing one by one, the headline, and a "Follow" end card, with soft sound cues. Reels reach people who don't follow you yet.
5. **Caption**: opens with the same hook (it's what shows in the feed), lists each stock with 🟢/🔴, adds the headline and a question to invite comments, then 3 fixed hashtags plus one for each stock shown (#nvidia, #palantir…). It gives no buy or sell advice, and headlines that read like advice are filtered out.
6. **Post**: in **draft mode** (the default) it opens a GitHub issue with the image and caption so you can review them, and GitHub emails you. Once auto-posting is on, it publishes to Instagram through Meta's official API.

It posts once a day, and skips a day that already has a post.

## Try it on your Mac

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m marketpost build                 # writes out/post.jpg and out/caption.txt
.venv/bin/python -m marketpost build --period week   # or day / month
```

## One-time setup: automatic posting

New Meta apps use **Instagram API with Unified Login**. You need a Facebook account to sign in to Meta for Developers, and a business portfolio (free). You don't need a Facebook Page.

### 1. Make your Instagram account Professional
In the Instagram app: **Settings > Account type and tools > Switch to professional account**. Pick **Creator** or **Business**.

### 2. Create a Meta app
1. Go to [developers.facebook.com/apps](https://developers.facebook.com/apps), then **Create app**.
2. Use case: **"Manage messaging & content on Instagram"** (under *All* or *Content management*; otherwise *Other*, type **Business**).
3. Connect it to a **business portfolio**. Create one if asked; it's free. The Unified login setup only appears for apps owned by a portfolio.

### 3. Create a login configuration
**Use cases > Manage messaging & content on Instagram > Customize > API setup with Unified login**:
1. Under **Configure your app**, click **Create new configuration**.
2. **Token expiration: Never.** This makes the token last until you revoke it.
3. **Edit permissions:** keep **instagram_basic** and **instagram_content_publish**. Remove ads and messaging permissions if it lets you.
4. Click **Use this configuration**. If it asks for a **Redirect URL**, enter `https://github.com/cptSparrow9/epic` and **Save**. It isn't used for posting.

### 4. Generate the token
In the same tab, under **Generate access tokens**:
1. Click **Add account**. If asked, invite your Instagram account as an **Instagram Tester**, then accept on instagram.com: **Settings > Website permissions > Apps and websites > Tester invites**.
2. Click **Generate token** and copy it. **It's shown only once**, so paste it into GitHub straight away (step 5).

### 5. Add the token to GitHub
Repo: **Settings > Secrets and variables > Actions > Secrets > New repository secret**
- Name `IG_ACCESS_TOKEN`, value: the token.

The Instagram account ID is looked up from the token. Keep the token private: don't paste it into chat, email or code.

### 6. Switch on GitHub Pages (for Reels)
Instagram needs the video at a public link that is served as a video, and GitHub Pages does that for free.
Repo: **Settings > Pages > Build and deployment > Source: Deploy from a branch**, Branch **`post-images`**, folder **`/ (root)`**, then **Save**.
Videos will then be at `https://cptsparrow9.github.io/epic/posts/…`. If Pages is off, the Reel fails but the image still posts.

### 7. Test a real post
**Actions > Daily AI stocks post > Run workflow**: set **mode** to `publish` (and tick **force** if a post was already made today). **period** lets you pick day, week or month by hand. The post should appear on your Instagram within a minute or two. If it fails, the log shows Meta's error message.

### 8. Turn on auto-posting
Go to **Settings > Secrets and variables > Actions > Variables > New repository variable**: `DRAFT_MODE` = `false`.

From then on, it posts by itself every day at about 5:35 pm Toronto time. To go back to review-first drafts, set `DRAFT_MODE` to `true`.

### Optional settings (repository variables)
- `BRAND_HANDLE` (e.g. `@yourhandle`; also shown on the Reel's end card), `BRAND_NAME`
- `HASHTAGS`: the fixed hashtags (default `#AIstocks #stockmarket #techstocks`); stock hashtags are added automatically
- `POST_FORMAT`: `both` (default: the image and the Reel every day), `reel` (only the video; falls back to the image if it fails) or `image`
- `WATCHLIST`: your own stocks, e.g. `NVDA,AMD,MSFT,GOOGL,ANT` (5 or fewer means all are shown daily); `MAX_STOCKS` from 1 to 5
- `IG_API_VERSION` (default `v27.0`): Meta retires each version about two years after release
- Older app on **Instagram Login** (graph.instagram.com, 60-day tokens)? Set `IG_API_HOST` = `graph.instagram.com`. The **Renew Instagram token** workflow then renews the token twice a month; it needs a `GH_SECRETS_TOKEN` secret (a fine-grained personal access token for this repo with *Secrets: Read and write*). With Unified login, that workflow skips itself.

To check a token on your Mac, put it in `.env` (copy `.env.example`), then run `.venv/bin/python -m marketpost check-token`. It prints only the account's username and ID.

## Files

| Path | What it does |
|---|---|
| `marketpost/market.py` | Stock closes (Yahoo Finance) and picking the biggest moves |
| `marketpost/news.py` | Tech/AI RSS headlines, scoring and the advice filter |
| `marketpost/image.py` | The 1080×1080 image |
| `marketpost/reel.py` | The Reel video (frames, sound, MP4 encoding) |
| `marketpost/story.py` | The hook wording shared by image and caption |
| `marketpost/caption.py` | Caption text |
| `assets/fonts/` | Montserrat typeface (SIL Open Font License, see `OFL.txt`) |
| `marketpost/instagram.py` | Instagram API publishing (create container, wait, publish) and token renewal |
| `.github/workflows/daily-post.yml` | Schedule, draft or publish, and image hosting |
| `.github/workflows/refresh-token.yml` | Renews 60-day Instagram Login tokens (not needed for Unified login) |

## Notes

- Yahoo Finance data through `yfinance` is free but unofficial. If it changes, the run fails, and GitHub emails you about the failed workflow.
- GitHub's scheduled runs can start 10 to 30 minutes late at busy times. Runs that start before 7 pm Toronto time still post.
- The Instagram API allows up to 100 posts per 24 hours, far above what this uses.
- The `post-images` branch keeps only the last 14 days of media and is rewritten each day, so the repo stays small.
- Reels made through the API can't use Instagram's music library; the video has its own soft sound cues.
