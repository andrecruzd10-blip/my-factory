# AUTOPILOT: connect your accounts (optional)

Studio mode already makes your clips and schedules them. Autopilot posts them for you. Type `post` and your Claude walks you through this page one step at a time, so you never have to read it all.

Each platform is separate. Connect one, switch autopilot on, and add the next whenever you like.

| Platform | Time | What you get |
|---|---|---|
| Instagram + Facebook | ~20 min, one setup covers both | Reels, Stories and Trial Reels posted automatically, and comment → DM with your link |
| YouTube | ~15 min + a one-time Google review | Shorts posted automatically with covers |
| TikTok | ~15 min | Each clip lands in your TikTok drafts with its caption; you tap **Post** |
| TikTok posts itself (Buffer, free) | ~5 min more | Every TikTok clip **publishes by itself**, in full HD, through your own free Buffer |

## Instagram + Facebook (Meta)
You need:
- an Instagram **Professional** account (Creator or Business), linked to a Facebook **Page**
- a free Meta developer app, which you create at [developers.facebook.com](https://developers.facebook.com) → My Apps → Create App → **Business**

It never needs Meta's App Review, because it only posts to your own accounts.

Your Claude gets your Page token with you in the Graph API Explorer and turns it into a **permanent** one. You paste the two keys into a box on a page Claude opens in your Chrome (`meta_key.py`), never into the chat, and it stores four secrets for you:
- `IG_USER_ID`
- `IG_ACCESS_TOKEN`
- `FB_PAGE_ID`
- `FB_ACCESS_TOKEN`

### Comment → DM: your link, delivered automatically
Your captions ask viewers to comment your keyword, for example BRAIN. Within 20 minutes the factory sends each of them your link in a private message, with your disclosure. It works on Instagram and Facebook, and nobody is messaged twice. Your control panel's **Messages** room counts DMs per keyword per 1,000 views, so you can see which word earns the most.

Every click is in **[SETUP_META.md](SETUP_META.md)**, written for someone who has never opened Meta for Developers. Your Claude switches it on in the same Meta setup as posting:
- the Page token gets two more permissions, `pages_messaging` and `instagram_manage_messages`
- Instagram → Settings → Messages and story replies → Message controls → **Allow access to messages** is turned on
- the repository variable `DM_AUTO` is set to `on`
- *Optional:* the variable `DM_TEXT` holds your own message, for example `Here's the free audio: {link}`. Your disclosure is always added.

**If you already use Meta's built-in auto-replies or ManyChat**, keep one system only, or people get two DMs. ManyChat (paid) adds follow-up sequences and lead capture. It is never needed.

## YouTube
You need a free Google Cloud project with **YouTube Data API v3** turned on, and an OAuth client. Your Claude starts `yt_key.py`: you paste the client secret into a box on a page in your Chrome and click Allow on Google's page. It stores three secrets for you:
- `YT_CLIENT_ID`
- `YT_CLIENT_SECRET`
- `YT_REFRESH_TOKEN`

**Publish** the OAuth consent screen to Production. In Testing mode the token dies after 7 days.

**One-time review:** Google keeps uploads from a brand-new API project private until the project passes the free YouTube API audit (a form, usually days to a few weeks). Your Claude fills it in with you. Until it passes, your clips still reach YouTube from the board in two taps.

## TikTok
You need a free TikTok developer app with **Content Posting API** and **Login Kit**. Your Claude starts `tiktok_key.py`: you paste the client secret into a box on a page in your Chrome and tap Authorize on TikTok. It stores three secrets for you:
- `TT_CLIENT_KEY`
- `TT_CLIENT_SECRET`
- `TT_REFRESH_TOKEN`

Clips land in your TikTok inbox as drafts, which lets you add a trending sound before you tap Post.

### TikTok that posts itself: your own free Buffer (new in 1.7.0)
TikTok only lets a personal app drop clips in your drafts. **Buffer** (buffer.com) is allowed to publish, and its **free plan** (3 channels, $0, no card) does it for you. Proven on our own accounts since 4 Dec 2026: no tap, and TikTok keeps the full 1080x1920 picture, because Buffer gets the factory's full-quality copy (drafts get a lighter copy for your phone).
1. Make a free account at **buffer.com** with **your own email** (never someone else's Buffer).
2. In Buffer: **Channels → Connect TikTok**. Buffer uses the TikTok account your browser is signed in to on tiktok.com, so sign in there as **your** TikTok first.
3. Your Claude starts `buffer_key.py` and opens a paste box in your Chrome. In Buffer: **Settings → API** (publish.buffer.com/settings/api) → **Create a new API key**, copy it, paste it in the box, click **Save**. It finds your TikTok channel by itself and stores:
   - secret `BUFFER_API_KEY`
   - variables `BUFFER_ORG_ID`, `BUFFER_TIKTOK_CHANNEL`, `TIKTOK_VIA` = `buffer`

Keep `tiktok` in `KT_PLATFORMS`. If Buffer ever fails on a clip, that clip goes to your TikTok drafts as before (if your TikTok app is connected), so nothing is lost. The factory never sends more than **5 TikToks a day** per account (TikTok's own limit for apps); a 6th waits for the next free slot. To go back to drafts: delete the variable `TIKTOK_VIA`.

## Switch it on
1. Repo → Settings → Secrets and variables → Actions → **Variables** tab → New variable: `AUTOPOST` = `on`
2. Secret `KT_PLATFORMS` = the platforms you connected, for example `instagram,facebook,youtube,tiktok`
3. Secret `KT_SLOTS` = your posting times. Your Claude writes it from what you told it in `start`.
4. Secret `KT_CTA_KEYWORDS` = your comment keyword(s), for example `BRAIN,MONEY`

The machine posts at most every 45 minutes per account, uses one source episode per day at most twice, and never posts the same clip twice.
