# Connect Instagram + Facebook: posting and comment → DM

**With your computer connected ([SETUP_COMPUTER.md](SETUP_COMPUTER.md)), your Claude does every step below in your browser. You only log in and click "Continue as…".** Without it, it takes about 20 minutes once: type `post` in Claude and it walks you through this page one step at a time. This page is for when you want to see every click. **You** = a click only you can make. **Claude** = Claude does it for you.

## 1. Instagram becomes a Professional account (2 min). You:
1. Open the Instagram app → your profile → **☰** (top right) → **Settings and activity**
2. **Account type and tools** → **Switch to professional account**
3. Choose **Creator** (or **Business**) and pick any category. It's free, and nothing about your account is lost.

## 2. Link Instagram to a Facebook Page (2 min). You:
1. No Facebook Page yet? **You**, by hand: go to facebook.com → **Menu** → **Page** → **Create new Page**. Use your name or brand. (Claude never creates an account or a Page for you; it can tell you each click.)
2. On the Page: **Settings** → **Linked accounts** → **Instagram** → **Connect account**, then log in to Instagram.

## 3. Let tools read your messages (30 sec). You:
In the Instagram app: **Settings and activity** → **Messages and story replies** → **Message controls** → turn on **Allow access to messages**. Without this, Meta blocks every automatic DM.

## 4. Create your free Meta app (4 min). You:
1. Go to **developers.facebook.com** and log in with the Facebook account that runs your Page. Click **Get started** if asked, and accept.
2. **My Apps** → **Create app** → choose **Other** → **Business** → name it, e.g. `My Factory` → **Create app**.
3. In the app: **App settings → Basic**. Tell Claude the **App ID** (a number, not a secret). Leave the **App secret** on the page: you paste it in step 5, into a box, never into the chat.

**Then switch the app to Live (2 min, after step 5). Claude does it; you may be asked to confirm.** Meta shows the posts of an app in Development mode only to people with a role on that app: your reels post fine but strangers never see them (our WB page: 159 machine reels, 0 plays, Nov 2026). App settings → **Basic**: Privacy Policy URL and User data deletion URL = `https://YOUR-NAME.github.io/my-factory/legal/privacy.html`, Terms of Service URL = `…/legal/terms.html`, Category = **Business**, an App icon if Meta asks (your logo, 1024×1024) → **Save changes**. Then **Publish** (top of the dashboard; the mode must read **Live** / *Publicada*). Meta's App Review is not needed for your own Page and Instagram.

## 5. Get your token (3 min). You click, Claude does the rest:
1. Open **developers.facebook.com/tools/explorer**
2. Top right: **Meta App** → choose your app. **User or Page** → **Get User Access Token**
3. Tick these permissions:
   `pages_show_list`, `pages_read_engagement`, `pages_read_user_content`, `pages_manage_posts`, `pages_manage_engagement`, `pages_messaging`, `publish_video`, `business_management`, `instagram_basic`, `instagram_content_publish`, `instagram_manage_comments`, `instagram_manage_insights`, `instagram_manage_messages`
4. **Generate Access Token** → continue as yourself → select your Page and your Instagram → **Save**
5. Claude opens a page with two boxes in your Chrome (`python3 meta_key.py <APP_ID>`). Paste the **App secret** in box 1 and the token from the top of the Explorer in box 2, and click **Save**. Never paste a key into the chat.

**Claude** then:
- turns it into a long-lived token (`oauth/access_token?grant_type=fb_exchange_token`)
- gets your **Page token**, which does not expire (`/me/accounts`)
- finds your Page ID and Instagram account ID (`/{page}?fields=instagram_business_account`)
- checks all of it with one test call

## 6. The secrets and two variables (Claude stores them; nothing for you to paste)
**`meta_key.py` has already stored the four Meta secrets below for you in step 5.** The list is here only so you know what exists. Claude sets the variables with `gh variable set`.

Go to your repository → **Settings** → **Secrets and variables** → **Actions**.

**Secrets** tab → **New repository secret**, one at a time. Claude gives you each value:

| Name | Value |
|---|---|
| `IG_USER_ID` | your Instagram account ID |
| `IG_ACCESS_TOKEN` | your Page token |
| `FB_PAGE_ID` | your Page ID |
| `FB_ACCESS_TOKEN` | your Page token (the same one) |
| `KT_CTA_KEYWORDS` | your keyword(s), e.g. `KT,BRAIN` |

**Variables** tab → **New repository variable**:

| Name | Value |
|---|---|
| `DM_AUTO` | `on` |
| `AUTOPOST` | `on`, when you want posting automatic too |

## 7. Prove it (3 min). Claude does it:
1. `python3 dm/dm_check.py --cloud`: tests the link, the word, reading comments, messages and sending with your real keys. Nobody gets a message. Claude fixes whatever is red and runs it again.
2. From a **second** account (a friend's), comment your word on one of your posts. Claude runs `python3 dm/dm_check.py --watch` and tells you the moment the DM goes out. It can land under **Message requests**.

Your own account can't be the test: Meta never messages a Page's own account. After this the factory checks itself every 6 hours and emails you if the DMs ever stop.

## Already using ManyChat or Meta's own auto-replies?
Keep one system, or people get two DMs. Either turn yours off, or leave `DM_AUTO` off.
