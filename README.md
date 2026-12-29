# Daily market posts for Instagram

**Morning brief** (weekdays, 8:45–9:25 am, so it is out before the 9:30 open): a video Story (Story only, not on the feed: it reached the fewest people as a Reel; `STORY_ONLY` variable) with S&P 500 and Nasdaq futures, Bitcoin and Ethereum (24 h), the 5 biggest **pre-market** movers among the AI stocks, US banks and the Canadian banks' New York listings, and the top 3 stories of the morning. It skips market holidays (no pre-market trading).

**Breaking** (checked every 15 minutes, 8 am–8 pm; at most 3 a day), a "BREAKING" Reel and Story for:
- **Big stock moves** (10:00 am–4:30 pm, skipping the noisy first 30 minutes): a stock or coin we follow moves about 5% (AI stocks), 3.75% (banks) or 7.5% in 24 h (crypto) **and** at least 3 outlets are reporting on that company, led by an on-topic headline from a trusted outlet (Reuters, CNBC, WSJ, Yahoo Finance, The Globe and Mail…). Once per company per day.
- **Macro news**: **Fed** or **Bank of Canada** rate decisions and **tariff** actions, reported by at least 2 outlets in the last 3 hours, with a trusted lead headline that states the decision (previews, "could/may" stories and opinion are filtered out). The post adds the market reaction: S&P 500 and Nasdaq futures and the 10-year yield. Once per topic per day.

- **War and geopolitics**: a military strike, invasion, ceasefire or sanctions involving a named country, reported by at least 2 outlets in the last 6 hours, with a trusted lead headline stating the action. The post adds S&P 500 futures, oil and gold. Once per country per day; text only (no combat images).

Breaking posts are at least 2 hours apart. Facts are shown side by side; the posts never claim the news caused a move. Opinion and tips ("looks too cheap", "price target", "here's why"), automated stock reports ("Some Information for Investors") and press releases are never used as a lead headline, in Breaking or in the Watch posts.

**Burry Watch** (checked every 15 minutes, 8 am–8 pm; at most 1 a day): Michael Burry's disclosed activity, from public sources only:
1. a new SEC filing by Scion Asset Management (13F, 13D, 13G) on EDGAR (Scion's last 13F was filed 2025-11-03, after it deregistered; this catches any new one);
2. news about Burry from at least 2 outlets in the last 24 hours, led by a trusted outlet's headline about him, plus today's move for the stocks named;
3. a new post on his Substack, *Cassandra Unchained*, about positions ("Another Short Story", the "Portpourri" portfolio review): public title, subtitle and link only. The posts themselves are paid and are not copied.
**Musk & Grok Watch** (checked every 15 minutes, 8 am–8 pm; at most 1 a day): news about Elon Musk and his companies (Tesla, SpaceX, xAI / Grok, Starlink, Optimus, robotaxi), from at least 2 outlets in the last 24 hours, led by a trusted outlet's headline that is about them, with Tesla's move (today's, or the last close when markets are closed) and any other followed stocks named. It also covers news about **Lauren Tan**'s work at xAI / SpaceXAI (Grok Bot): published coverage only (via Google News and the feeds above, no social media), and only when the story also names Grok, xAI, SpaceX(AI), Musk or Cursor, so that other people with the same name aren't picked up. The usual check applies: 2+ outlets and a trusted lead headline.

**Trump Watch** (checked every 15 minutes, 7 am–10 pm; at most 3 a day, 2 hours apart): President Trump's major actions (military orders and strikes, executive orders, sanctions, nominations, pardons, foreign policy) and market-related statements, from news coverage (Truth Social blocks automated access). At least 2 outlets in the last 3 hours must report it, led by a trusted outlet's headline that starts with him ("Trump says…", "Trump threatens…"), and it must be about markets: tariffs, trade, China, the Fed and rates, taxes, oil, crypto, AI and chips, or a followed company. Rallies, campaigns, polls, feuds and opinion pieces are skipped. A war event is posted by Breaking first; his follow-up actions on it can then appear in Trump Watch. Tariff and rate *decisions* go to Breaking, so nothing is posted twice; his opinions about rates ("Trump says the Fed should cut") are never mistaken for a Fed decision. Neutral: headline, sources, S&P 500 and Nasdaq futures, plus any stock named.

Note that 13F filings never show shares sold short. If the SEC ever blocks the requests, set a `SEC_USER_AGENT` repository variable to "your-app-name your-email".

Then three evening themes, each posting **a Reel and a Story** every day (Toronto time):

| Theme | Tracks | Posts from |
|---|---|---|
| `ai` | 62 stocks across the AI build-out: **AI** (NVIDIA, Microsoft, Alphabet, Meta, Amazon, Anthropic), **data centers** (Nebius, CoreWeave, Vertiv, Equinix, Digital Realty, Super Micro, Dell), **semiconductors** (AMD, Broadcom, TSMC, Arm, Intel, Qualcomm, ASML, Applied Materials, Lam Research), **AI networking** (Arista, Cisco, Marvell, Credo, Ciena, Coherent), **memory & storage** (Micron, Western Digital, Seagate, SanDisk), **robotics** (Tesla, Intuitive Surgical, Symbotic, Teradyne, Rockwell), **cybersecurity** (CrowdStrike, Palo Alto Networks, Zscaler, Fortinet, Cloudflare, SentinelOne), **AI software & agents** (Palantir, Oracle, Salesforce, ServiceNow, Snowflake, UiPath), **space & defense** (Lockheed Martin, RTX, Northrop Grumman, General Dynamics, Rocket Lab, AST SpaceMobile), **nuclear energy** (Constellation, Vistra, Oklo, NuScale, Cameco, BWX Technologies, Centrus). Each row shows the sector. | 5 pm |
| `banks` | US: JPMorgan, Bank of America, Wells Fargo, Citi, Goldman Sachs, Morgan Stanley, U.S. Bancorp, PNC; Canada's Big Six: RBC, TD, Scotiabank, BMO, CIBC, National Bank (in C$) | 6 pm |
| `crypto` | Bitcoin, Ethereum, XRP, BNB, Solana, Dogecoin, Cardano, TRON, Avalanche, Chainlink, Polkadot, Litecoin | 8 pm |

**AI stocks extras:**
- **Explained** (Wednesdays and Sundays, noon–3 pm): a 6-slide carousel that explains one idea behind the news (short selling, 13F filings, Fed rates and tech stocks, war and oil, pre-market and futures, tariffs, market cap, P/E, earnings reactions, ETFs), ending with "Save this" and "Send it to a friend who…". Saves and shares are what Instagram rewards most. The 10 hand-written explainers (`marketpost/explain.py`) rotate, one per posting day.
- **Saturday: weekly sector carousel** (10 slides, 1080×1350) in place of the weekly Reel: a heatmap cover ranking the 9 sector groups by average weekly move ("Data centers led, Cyber lagged"), then one slide per sector with every stock, best and worst highlighted. ("AI" and "AI software & agents" share a slide, because Instagram's API allows 10 slides.)
- **Weekdays: a second Story** with the daily sector heatmap, so followers see every sector at a glance.

Each post shows the **5 biggest moves**, up or down:
- **Stock themes:** Mon–Fri the daily close; Saturday the week in review; Sunday the month in review; on that market's holidays, the week in review.
- **Crypto:** trades every day, so always the last 24 hours.

For each post, GitHub Actions:
1. **Prices** from Yahoo Finance, and the top **headline** for the theme from free RSS feeds (CNBC, WSJ, TechCrunch, The Verge, The Globe and Mail, Financial Post, CBC, Cointelegraph, Decrypt), preferring stories about the assets shown.
2. **Image**: a 1080×1080 JPEG with a big hook line built from the biggest move (e.g. "Anthropic soars ▲12.8% as AI stocks rally"), an up/down tally, a scoreboard with bars, the headline and the sources. On quiet days the hook leads with the pattern instead ("9 of 14 bank stocks rise", with the average move as the big number); dead-quiet days are skipped rather than posting a dull update. The background glows green on up days and red on down days. Verbs scale with the move and with how much the theme usually moves, so the wording stays accurate.
3. **Reel**: a vertical video (1080×1920), 9 s, or 10–14 s when narrated. The hook is on screen from the very first frame (people decide in under a second), then the bars grow one by one, the headline appears, and a "Follow" end card closes it, with soft sound cues. Short Reels get watched to the end and replayed more.
4. **Caption**: the hook first (it shows in the feed), each asset with 🟢/🔴, the headline, a question about that post's story (e.g. "Did you see Anthropic's 27.5% move this week coming?"), then 5 hashtags: 2 for the theme plus the 3 biggest movers. It gives no buy or sell advice, and headlines that read like advice are filtered out.
5. **Story**: a vertical summary (the finished scoreboard, plus "Today's Reel is on @yourhandle") shared to your Story, which keeps you at the top of followers' feeds.
6. **Post**: in **draft mode** (the default) it opens a GitHub issue per post so you can review it. Once auto-posting is on, it publishes to Instagram through Meta's official API.

**AI voiceover (off by default):** in the A/B test, silent Reels reached about twice as many people as voiced ones (33 vs 16 a Reel, Dec 2026), so the voice is now off. When on, Reels are narrated by a free, open-source AI voice ([Piper](https://github.com/rhasspy/piper), voice "Amy", downloaded and cached by the workflow), with big on-screen captions in sync. The script is written from the post's data, e.g. "Anthropic jumps 14.2 percent this week as most AI stocks climb. NuScale up 13 percent, Teradyne down 13.7 percent." Voiced and silent Reels alternate by day and theme; voiced posts say "🎙️ Narrated by an AI voice" in the caption, and the weekly report compares the two groups. Repository variable `VOICE`: `never` (default), `ab` or `always`; `VOICE_MODEL` picks another Piper voice (e.g. `en_US-ryan-high`).

**Trial Reels:** breaking-news Reels post as Instagram *trial Reels*: shown to people who don't follow the account first, and added to the profile automatically if they do well. If the account can't post trial Reels, they post as normal Reels. Repository variable `TRIAL_REELS`: comma-separated themes (default `breaking`; set to `none` to turn off).

**Images on big-news posts:** a round photo badge on Musk & Grok Watch and Trump Watch, and on Fed, tariff and war Breaking posts when the headline names an official with an approved portrait (Trump, Vance, Powell, Bessent, Lutnick, Rubio, Hegseth; the first one named wins), and company logo cards on breaking stock posts and stock tiles. Only hand-picked files are used, never fetched at run time: logos in `assets/logos/` are official logos from Wikimedia Commons that are public domain or CC0 (`credits.json` records each file; logos identify the company), and photos in `assets/people/` are public-domain U.S. government photos (Musk: U.S. Air Force / Trevor Cokley; Trump and Vance: the 2025 official White House portrait; Hegseth, Rubio, Bessent, Lutnick, Powell: official Defense, State, Treasury, White House and Federal Reserve portraits), credited on the image and in the caption. `IMAGES=off` turns them off.

**Every Monday** a second workflow opens a GitHub issue with a **weekly report**: followers and growth, totals, a breakdown by theme, by format (image vs Reel) and by day, the top 3 posts, and plain-language takeaways ("Crypto posts did best…", "Reels got 2.3× the likes…").

The workflow runs every 15 minutes; each theme posts once a day, during the 3 hours from its posting hour, so a skipped or late GitHub run doesn't lose the day. A theme counts as done only once something was published (or a draft opened).

## Try it on your Mac

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m marketpost build --theme ai              # writes out/post.jpg, reel.mp4, caption.txt
.venv/bin/python -m marketpost build --theme crypto --no-reel # or banks; skip the video
.venv/bin/python -m marketpost build --theme ai --period week # or day / month
.venv/bin/python -m marketpost build --theme morning --as-of 2026-12-21T09:00  # replay a past morning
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
**Actions > Daily market posts > Run workflow**: pick a **theme** (`morning`, `ai`, `banks`, `crypto` or `all`), set **mode** to `publish`, and tick **force** if that theme already posted today. **period** lets you pick day, week or month for the stock themes. The post should appear on your Instagram within a minute or two. If it fails, the log shows Meta's error message.

### 8. Turn on auto-posting
Go to **Settings > Secrets and variables > Actions > Variables > New repository variable**: `DRAFT_MODE` = `false`.

From then on, it posts by itself: the morning brief on weekdays before the open, then AI stocks from about 5 pm, banks 6 pm and crypto 8 pm (Toronto time). To go back to review-first drafts, set `DRAFT_MODE` to `true`.

### Reliable timing: external timer (recommended)
GitHub's own schedule is unreliable (some days it starts only a few of the planned runs), so a free timer at [cron-job.org](https://cron-job.org) starts the workflow every 15 minutes:
1. GitHub: **Settings (your profile) > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token**. Repository access: only `epic`. Permissions: Repository > **Actions: Read and write**. Copy the token.
2. cron-job.org: create a free account, then **Create cronjob**:
   - URL: `https://api.github.com/repos/cptSparrow9/epic/actions/workflows/daily-post.yml/dispatches`
   - Schedule: every 15 minutes
   - Advanced: method **POST**; headers `Authorization: Bearer <your token>`, `Accept: application/vnd.github+json`; body `{"ref":"main","inputs":{"scheduled":"true"}}`
3. Save and use **Test run**: GitHub's Actions tab should show a new "Daily market posts" run within seconds.

These runs follow the posting windows, exactly like the built-in schedule, and posts are never duplicated.

### Weekly report: add reach, views, saves and shares (optional)
The report works with your current token (likes, comments, followers). For reach, views, saves and shares, add a permission:
1. Meta app: **Use cases > Manage messaging & content on Instagram > Customize > API setup with Unified login > Configure your app**: edit your configuration's permissions and add **instagram_manage_insights** (or create a new configuration with it, expiration *Never*).
2. **Generate access tokens > Generate token** again, and replace the `IG_ACCESS_TOKEN` secret (and your `.env`) with the new token.

Run it any time: **Actions > Weekly Instagram report > Run workflow**.

### Optional settings (repository variables)
- `BRAND_HANDLE` (e.g. `@yourhandle`): shown on every image and on the Reel's end card
- `STORIES`: `true` (default) shares each post's summary to your Story; `false` turns that off
- `STORY_ONLY`: themes posted to the Story only (default `morning`; `none` for none)
- `TRIAL_REELS`: themes posted as trial Reels (default `breaking`; `none` for none)
- `POST_FORMAT`: `reel` (default: the Reel only; the image is posted only if the Reel fails), `both` (the image and the Reel) or `image`
- `WATCHLIST_AI`, `WATCHLIST_BANKS`, `WATCHLIST_CRYPTO`: replace a theme's list with Yahoo Finance symbols, e.g. `NVDA,AMD,MSFT` or `BTC-USD,ETH-USD`. A name can follow a colon (`NVDA:NVIDIA`). With 5 or fewer, all are shown every day. (`WATCHLIST` still works for AI.)
- `HASHTAGS_AI`, `HASHTAGS_BANKS`, `HASHTAGS_CRYPTO`: a theme's fixed hashtags (keep it to 2); the 3 biggest movers' hashtags are added automatically
- `MAX_STOCKS`: how many assets per post, 1 to 5 (default 5)
- `IG_API_VERSION` (default `v27.0`): Meta retires each version about two years after release
- Older app on **Instagram Login** (graph.instagram.com, 60-day tokens)? Set `IG_API_HOST` = `graph.instagram.com`. The **Renew Instagram token** workflow then renews the token twice a month; it needs a `GH_SECRETS_TOKEN` secret (a fine-grained personal access token for this repo with *Secrets: Read and write*). With Unified login, that workflow skips itself.

Posting times, lists, labels and news feeds for each theme are in `marketpost/themes.py`.

To check a token on your Mac, put it in `.env` (copy `.env.example`), then run `.venv/bin/python -m marketpost check-token`. It prints only the account's username and ID.

## Files

| Path | What it does |
|---|---|
| `marketpost/themes.py` | The themes: assets, labels, hashtags, feeds, posting hours |
| `marketpost/morning.py` | The morning brief: futures, pre-market movers, top stories, Reel and Story |
| `marketpost/trump.py` | Trump Watch: market-related statements, from news coverage |
| `marketpost/musk.py` | Musk & Grok Watch: news about Musk, Tesla, SpaceX, xAI / Grok |
| `marketpost/burry.py` | Burry Watch: Scion SEC filings, news coverage, Substack titles |
| `marketpost/brand.py` | Curated logos and public-domain photos (assets/logos, assets/people) |
| `marketpost/voice.py` | AI voiceover: scripts, Piper speech, captions, A/B split |
| `marketpost/explain.py` | Explained: the weekly explainer carousels (hand-written, rotating) |
| `marketpost/sectors.py` | Sector groups, the weekly carousel and the daily heatmap Story |
| `marketpost/breaking.py` | Breaking posts: big intraday moves plus confirmed news (Yahoo per-stock feeds), and Fed / Bank of Canada / tariff news |
| `marketpost/market.py` | Prices (daily closes; 24-hour for crypto) and picking the biggest moves |
| `marketpost/news.py` | RSS headlines per theme, scoring and the advice filter |
| `marketpost/image.py` | The 1080×1080 image |
| `marketpost/reel.py` | The Reel video (frames, sound, MP4 encoding) and the Story image |
| `marketpost/story.py` | The hook wording shared by image and caption |
| `marketpost/caption.py` | Caption text |
| `assets/fonts/` | Montserrat typeface (SIL Open Font License, see `OFL.txt`) |
| `marketpost/instagram.py` | Instagram API publishing (create container, wait, publish) and token renewal |
| `.github/workflows/daily-post.yml` | Hourly schedule, draft or publish, for each theme that's due |
| `marketpost/report.py` | The weekly performance report |
| `.github/workflows/weekly-report.yml` | Opens the report issue every Monday; keeps follower history on the `stats` branch |
| `scripts/due.py` | Which themes should post now |
| `scripts/upload_media.sh` | Puts the day's image and video on the `post-images` branch (GitHub Pages) |
| `.github/workflows/refresh-token.yml` | Renews 60-day Instagram Login tokens (not needed for Unified login) |

## Notes

- Yahoo Finance data through `yfinance` is free but unofficial. If it changes, the run fails, and GitHub emails you about the failed workflow.
- GitHub's scheduled runs can start late at busy times; each theme has a 3-hour window, so a late run still posts.
- The Instagram API allows up to 100 posts per 24 hours; this uses up to 17 (morning brief, up to 3 breaking posts, 1 Burry Watch and 3 evening themes, each a Reel + Story, plus the heatmap Story).
- Daily-close posts take today's close from Yahoo's 5-minute bars (its daily bars can lag for hours after the close).
- Pre-market quotes are thinner and can lag; the morning brief says so and shows the time of the data. Futures use the 4 pm ET price as the previous close, because Yahoo's daily futures bars are unreliable.
- The `post-images` branch keeps only the last 14 days of media and is rewritten each day, so the repo stays small.
- Reels made through the API can't use Instagram's music library; the video has its own soft sound cues.
