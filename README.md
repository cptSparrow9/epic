# Daily market post for Instagram

Every weekday at about 5:35 pm Toronto time, GitHub Actions:

1. **News**: gets closing figures for the S&P 500 and TSX from Yahoo Finance, and picks the top market headline from free RSS feeds (CNBC, The Wall Street Journal, The Globe and Mail, CBC News).
2. **Image**: draws a 1080×1080 JPEG with both index moves, a one-month chart, the headline and the sources.
3. **Caption**: writes a short factual summary with hashtags. It gives no buy or sell advice, and headlines that read like advice are filtered out.
4. **Post**: in **draft mode** (the default) it opens a GitHub issue with the image and caption so you can review them, and GitHub emails you. Once auto-posting is on, it publishes to Instagram through the official Graph API.

It skips weekends, days when both markets are closed, and days that already have a post.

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
   - **Variables (optional):** `BRAND_NAME`, `BRAND_HANDLE` (e.g. `@yourhandle`), `HASHTAGS`. Set `IG_API_HOST` to `graph.instagram.com` only if your token comes from *Instagram Login* rather than Facebook Login.
3. Go to **Actions > Daily market post > Run workflow** for a test run (tick *force*). A draft issue should appear under **Issues**.

To check the token on your Mac, copy `.env.example` to `.env`, fill it in, and run `.venv/bin/python -m marketpost check-token`. It prints only the account's username.

### 3. Turn on auto-posting

When you're happy with the drafts, add the repository variable **`DRAFT_MODE` = `false`**. To return to drafts, delete it or set it to `true`.

To post one day by hand, run the workflow with mode **publish**.

## Files

| Path | What it does |
|---|---|
| `marketpost/market.py` | Index closes and one month of history (Yahoo Finance) |
| `marketpost/news.py` | RSS headlines, scoring and the advice filter |
| `marketpost/image.py` | The 1080×1080 image |
| `marketpost/caption.py` | Caption text |
| `marketpost/instagram.py` | Graph API publishing (create container, wait, publish) |
| `.github/workflows/daily-post.yml` | Schedule, draft or publish, and image hosting |

## Notes

- Yahoo Finance data through `yfinance` is free but unofficial. If it changes, the run fails, and GitHub emails you about the failed workflow.
- GitHub's scheduled runs can start 10 to 30 minutes late at busy times. Runs that start before 7 pm Toronto time still post.
- The Instagram API allows up to 100 posts per 24 hours, far above what this uses.
