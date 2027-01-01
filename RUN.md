# Clipping factory – nightly run book

Owner: Aleš (reports in Slovenian). Posting account: **@bestclips.4you** (TikTok + Instagram) and YouTube channel **peak moments gt6** (Shorts).
Niche (since 2026-12-26): Fortnite / gaming streamer clips. Campaigns and their rules: `campaigns.json` (read it every run).
All heavy work runs on GitHub Actions; outputs land on the `results` branch (this session cannot read the
Actions API, so always poll `git ls-remote origin results` and fetch with
`git fetch --depth 1 origin +results:refs/remotes/origin/results`).

Batch id = the date the PREP run starts, `YYYYMMDD` in Europe/Ljubljana.

## Chrome fallback (Aleš asked 2027-01-01; applies to PREP, POST and every other step)
- Whatever a plugin/connector, the post workflow, GitHub Actions or the built-in browser cannot do (error, missing tool,
  rejected key, platform not supported), do it through **Claude in Chrome** instead of skipping it: posting, submitting on
  Content Rewards, reading campaign pages and view counts, downloading footage a campaign offers.
- This goes before older wording in this file and in the task prompt (e.g. "publish Instagram through the post workflow").
- Retry the plugin once at most, then switch. Before publishing in Chrome, check on the profile that the failed attempt
  did not go out after all (never post a clip twice), and check the account (Hard rules).
- Chrome is no way around a limit or a block: a login, CAPTCHA, verification code, a daily limit or an action block shown by
  the platform itself still means stop that platform, report it and carry on with the rest. All Hard rules stay in force.
- Chrome not reachable (computer off, Chrome closed): finish everything else, keep the clip in the plan with a note of what
  is missing, and tell Aleš in the report exactly what is left.

## Growth rules (read every run; goal = maximum views)
- Read `insights.md` (weekly learnings from real metrics) and follow it; it overrides the defaults below.
- Length 15–25 s (max 30). Open on the action (cold open of the payoff 1–2 s), cut every dead second
  (menus, loading, silence, pause screens), end on a frame that flows back into the first one (loop).
- Freshness first: prefer the newest stream; a moment from the last 24 h beats a better one from 4 days ago.
- Search keywords everywhere: on-screen hook, caption and YouTube title contain the game actually
  played ("Fortnite", "GTA 6"), the creator name and what happens ("police chase", "fail", "crash", "rage").
- Instagram gets a first comment that invites replies (a short question about the clip, e.g.
  "Would you survive that chase? 👇"); put it in the post as `first_comment`.
- Respect `platforms_paused` in campaigns.json: do not post to a paused platform before its `until` date.
- Never repost or recycle a clip; never delete posts.
- Banners come ONLY from campaigns.json (render.py enforces it) — never put one creator's banner on another creator's clip.
- `top_clips_7d` has `vod_id` + `vod_offset` (exact second in the VOD). Use them to locate proven moments, but on
  crowded campaigns (many clippers, e.g. Brett) skip the top 3 most-viewed moments — dozens of clippers post the same
  ones and Instagram/TikTok suppress near-duplicates. Prefer strong moments others are unlikely to have cut.
- Make every clip visibly transformed (own hook, captions, split layout, cut list) so it is not a duplicate.
- Hashtags: 3–5 specific ones for the game actually played (#fortnite #fortniteclips #<creator> #<what happens, e.g. #squadwipe>); no #fyp/#viral.
- Captions differ per platform: TikTok short and punchy (hook question + tags), Instagram one more sentence + the
  first_comment question, YouTube title ≤ 70 chars with game + creator name + what happens.
- ENGAGEMENT decides approval, not only views (Prospering: min 2 %; Brett rejected a 2,294-view clip for "Low engagement").
  Prefer moments people argue about or react to (clutch, robbery, fail, funny line), and close every caption with a
  specific question about the clip. Never ask for or fake engagement in other ways.

## Mode PREP (21:47 evening = 3 clips for slots 1–3, batch YYYYMMDD; 14:47 afternoon = 2 clips for slots 4–5, batch YYYYMMDD-a)

1. Read `campaigns.json`, `results/state/used.json` (on results branch; may not exist) and the last `results/plan/*` files.
2. Check each campaign page on Content Rewards is still accepting clips and has budget (public page
   `https://contentrewards.com/c/campaigns/<cr_id>` — if the browser is not available, skip this check).
3. Write `triggers/analyze.txt` with `channels=<twitch channels of active campaigns, comma separated>`
   (a campaign with `analyze_specs` uses those entries instead of its channel, e.g. `lacy@2951415949:2860-10090`
   = only that VOD, only those seconds; CORE allows nothing else). Skip campaigns whose `status` starts with "paused".
   Also set `max_seconds=5400`, `batch=<batch>` and push to main. Twitch only (YouTube sources such as Foltyn are
   skipped until YouTube download is verified). Wait for `results/analyze/<batch>/analysis_<channel>.json`
   (poll every 60 s, up to 90 min).
   analyze.py skips a VOD that is still being recorded (streamer live) and takes the newest finished one; for long streams
   it analyses a window around the most viewed viewer clip (`vod.window`), timestamps stay in VOD seconds. To analyse another
   part or VOD use `channel@<vod_id>:<start>-<end>`. A new push to analyze.txt CANCELS a running analysis - push once, then wait.
   In the same push (or right after), also write `triggers/buffer_check.txt` = `run=<batch> metrics` — this runs the
   read-only buffer-check workflow, which writes `results/buffer_check/buffer_metrics.json` (views, likes, avg watch
   time per published post; never posts or changes anything). Buffer's TikTok numbers are usually 0 (Buffer gets no
   TikTok analytics) — ignore TikTok, use Instagram. If the file does not arrive, carry on without it.
4. Pick the **3 best moments** across all channels, like a professional clipper:
   - Past performance (`buffer_metrics.json`) is only a **light hint**, never the main criterion: the moment's own
     quality (reaction, action, payoff) always decides. Use it at most as a tie-breaker between equally good moments
     (e.g. which creator/type of moment holds viewers longer). Never drop a campaign or a strong moment because of it.
   - Prefer moments that also appear in `top_clips_7d` (viewer-made Twitch clips, by views), then loudness
     peaks with a strong reaction in the transcript (laughs, shouting, crash, fail, chase, insane outcome).
   - Each moment must be from a stream inside the campaign's allowed date range, never already in `used.json`.
   - Banned: anything sexual / strip club / nudity, slurs, hate, drugs or vaping, gambling, real violence,
     negativity about the creator, politics, fake reactions. When unsure, skip the moment.
   - 15–35 s final length. Cut dead air (menus, loading, silence) with a cut list. Start on the action:
     optionally a 1–2 s cold open of the payoff as the first segment, then the build-up.
   - Write a curiosity hook (max 2 lines, ≤ 22 characters per line, no emojis) that does not spoil the payoff.
     Text position is fixed in render.py (Aleš, 2026-12-28): never at the top, the iPhone camera and the app's tabs cover it
     (y < 280 of 1920). Split layout: hook in the band between facecam and gameplay; full layout: hook at y ≈ 300.
5. For each clip decide the layout from a frame: `split` (facecam in a corner + gameplay) with facecam box
   fractions, or `full` (IRL / no facecam). To check: render once, look at frames, adjust and re-render.
6. Write `triggers/render.json` = `{"batch": "<batch>", "clips": [...]}` (fields documented in
   `scripts/render.py`; `banner` = campaign banner from `assets/` when the campaign has one) and push.
   Wait for `results/render/<batch>/` (poll 60 s, up to 60 min).
7. REVIEW every clip (fetch the mp4, extract frames at 0.5 s, 25 %, 50 %, 75 %, end-1 s and look at them):
   hook readable and centered, face visible (Brett campaign: Brett's face + banner required), captions on the
   seam and readable, no dead air, nothing banned, audio present. Fix + re-render at most 2 times; drop a clip
   that still fails. Never ship a clip you are not sure about.
8. Write `results/plan/<batch>.json` on the results branch. If that file ALREADY EXISTS, clips in it were prepared in advance:
   keep them exactly as they are and only fill the free slots (one prepared clip in slot 1 -> make 2 more for slots 2 and 3).
   `{"batch", "clips": [{"id", "campaign", "cr_id", "video_url", "slot": 1|2|3, "texts": {"tiktok", "instagram", "youtube", "youtube_title"}, "status": "ready"}]}`
   - `video_url` = `https://raw.githubusercontent.com/jon1312/clipping-factory/results/results/render/<batch>/<id>.mp4`
   - Caption: line 1 = the campaign's required tag (`tag_first_line`, per platform if it is an object),
     line 2 = a short hook sentence in English, then 3–5 hashtags for the game played (see Growth rules).
     Unique caption per clip. No emojis spam, no links. If the campaign has `creator_hashtags`, add the hashtag of
     every creator who appears in the clip (CORE: #Fortnite + #Lacy / #Stableronaldo is required).
   - Spread the 2-3 clips of a batch across the active campaigns instead of all from one.
     BULLSEYE BASKETBALL (`stock` in campaigns.json): the clips are already finished. Leave it out of analyze.txt and render.json.
     In the EVENING batch take the FIRST clip with `status: free` from `results/stock/bullseye.json`, copy it unchanged into the
     plan as slot 1 (`status: ready`, `youtube_skip: false`) and set its status there to `planned <batch>` in the same push.
     Bullseye pays best and from about 670 views, so its clip goes to YouTube first.
     One per day. No free clip left or budget gone = say so in the report and make a normal clip instead.
     Current split (since 2026-12-30, Prospering and Bullseye are out of budget): 3 clips = 2 × Reach Fortnite + 1 × Brett;
     2 clips = 1 × Reach + 1 × Brett. Rotate the three Reach campaigns, fewest clippers first.
     Reach: analyze only the parts in `analyze_specs` (one VOD per run), measure the facecam box on a frame of each VOD, no banner
     and no logos at all, name the creator in the hook or caption, use the campaign's two hashtags on every platform, and choose
     only funny or surprising moments that show the creators in a good light. Every clip goes to YouTube too (see 4b): always write its YouTube text and title.
     If one creator has no strong unused moment, take the other - never ship a weak clip to fill a slot.
     POST: if the campaign page says "Out of budget" or Submit clip is disabled, check that BEFORE posting and skip the clip.
9. Add the chosen moments to `results/state/used.json` (`{"<vod_id>": [[start, end], ...]}`) and push.
10. Report to Aleš in Slovenian (SendUserMessage + PushNotification): which 3 clips, from which campaigns
    (optionally one short line with total Instagram views so far).

## Mode POST (slots: 00:23 = 1, 02:23 = 2, 03:23 = 3 → batch = yesterday YYYYMMDD; 17:23 = 4, 19:23 = 5 → batch = today YYYYMMDD-a; Europe/Ljubljana)

Batch: see the slot table above.
1. Fetch the results branch, read `results/plan/<batch>.json`, take the clip with this run's slot and
   `status: ready` (never before its `post_not_before`, if set). If none, report and stop.
1b. CATCH-UP (Aleš asked for this on 2026-12-08): also check the plans of the last 48 h for clips that are still
   `status: ready` although their slot time has already passed (a POST run did not happen). Post them in this same run,
   after this slot's clip, one at a time (own post.json push, wait for the result, TikTok + Content Rewards as below),
   oldest first. Never post a clip twice; skip clips whose plan is older than 48 h (mark them `status: skipped_stale`,
   they are no longer fresh). Mention every caught-up clip in the report.
2. Channel ids (second Buffer account, key is GitHub secret BUFFER_API_KEY):
   TikTok `6b0ef3238541f09ecb0b724f`, Instagram `6b0ef1ea8541f09ecb0b5fb8`, YouTube `6b142df48541f09ecb576ba4`.
   YouTube post = `{"service": "youtube", "channelId": "6b142df48541f09ecb576ba4", "text": <description: tag line + hook sentence + hashtags incl. #shorts>, "title": <youtube_title, max 90 chars, hook-style, includes the creator name and the game>}` (published as a public Short, category Gaming).
   Only post to platforms the campaign pays for (`campaigns.json` → platforms).
   Since 2026-12-30 Buffer was used for Instagram only (since 2027-01-01 not even that, see 2b): YouTube goes through Chrome (3c), and leave `first_comment` out
   (Buffer free plan rejects the whole Instagram post with it).
2b. INSTAGRAM SINCE 2027-01-01: post it NATIVELY through Claude in Chrome (3d). Buffer answers HTTP 401 (the GitHub secret
   BUFFER_API_KEY is rejected since 2026-12-31). Do NOT write `triggers/post.json` for Instagram, skip step 3 completely,
   until Aleš says that he has renewed the key. Never type or handle the key yourself.
3. Write `triggers/post.json` (`draft: false`, `batch`, `clip_id`, `video_url`, `posts` with service,
   channelId, text) and push. Wait for `results/posts/<batch>/post_<clip_id>.json` (poll 30 s, up to 15 min).
3b. TIKTOK is posted NATIVELY through Claude in Chrome (Aleš's Chrome, signed in as bestclips.4you), not Buffer
   (leave TikTok out of post.json). Load the chrome-browser skill, then the Claude in Chrome tools in one ToolSearch.
   - Download the clip's `tt_path` from the plan if it has one, else `results/render/<batch>/<id>_tt.mp4` (≤ 3.8 MB copy) into the session's start folder (e.g. /home/claude).
   - tabs_context_mcp(createIfEmpty) → new tab → https://www.tiktok.com/tiktokstudio/upload → check the signed-in
     account is @bestclips.4you (see Hard rules) → `find` the hidden
     file input → `file_upload` with origin https://www.tiktok.com.
   - Popups: "automatic content check" → Prekliči/Cancel; tips ("Phone mode") → Razumem/Got it.
   - Click **Zvoki / Sounds** (editor opens). From the "Zate / For you" or popular list pick a trending sound that fits
     gaming/GTA (instrumental beats preferred; never a sound with lyrics that would drown the streamer). Add it with +,
     set the added sound volume to ~10–15 % and keep the original audio at 100 %, then **Shrani / Save**.
   - Description: the plan's TikTok caption (tag line, hook sentence, hashtags). "Kdo lahko vidi / Who can watch" = Vsi/Everyone.
     Leave all other settings as they are (do not enable content check or change account settings).
   - Click **Objavi / Post**, wait for success, then open https://www.tiktok.com/@bestclips.4you, take the newest
     video's URL as the TikTok link. Close the tabs you opened.
   - If a CAPTCHA, login or anything unexpected appears: stop TikTok for this slot, report it, continue with the rest.
   - FALLBACK if the Claude in Chrome tools are not available at all: post TikTok through Buffer instead (add
     `{"service": "tiktok", "channelId": "6b0ef3238541f09ecb0b724f", "text": <TikTok caption>}` to post.json).
     Never do both for the same clip. Say in the report that it went out through Buffer, without a trending sound.
4. As soon as each `externalLink` is there, submit it to Content Rewards **within 30 minutes of publishing**,
   in the built-in browser (Claude_Browser tools; Aleš is signed in with Google):
   open `https://contentrewards.com/c/campaigns/<cr_id>`, click **Submit clip**, paste the link (or pick the
   new post from the list the panel shows), tick "I've read the requirements…", click **Submit clip**,
   confirm it shows as submitted. If the built-in browser is unreachable, do the same in Claude in Chrome
   (Aleš's Chrome is signed in to Content Rewards too; sign-in with Google if asked and the account picker shows
   zupancic.jonnn@gmail.com — never type a password). If `externalLink` stays empty, open the panel anyway — it lists new posts
   from the linked accounts; pick the one just published.
   CAREFUL: the panel preselects the newest post, whatever its campaign. Before submitting, look at the ticked posts and
   deselect any clip of another creator (seen 2026-12-27: a Prospering post was preselected in Brett's campaign).
3c. YOUTUBE is posted NATIVELY through Claude in Chrome (Aleš decided 2026-12-30: Buffer free plan now rejects
   "Automatic publishing to YouTube"). Leave YouTube out of post.json. For EVERY clip whose campaign pays for YouTube (see 4b).
   - Download the clip's full `video_url`; the upload tool takes max 10 MB, so re-encode if bigger
     (`ffmpeg -c:v libx264 -preset veryfast -b:v 2800k -maxrate 3200k -bufsize 6000k -c:a aac -b:a 160k -movflags +faststart`,
     stays 1080x1920) and put it in /mnt/user-data/outputs/ (only files there can be uploaded).
   - Chrome's default Google account is Jon Zupančič (wrong channel). Open https://studio.youtube.com/?authuser=1 and check
     the channel name is **peak moments gt6** (channel UCMlXUUlgGZVLT7kPLbRA2BA, account clips.cladue@gmail.com) before anything else, and once more on the Vidnost step right before Objavi.
   - Open https://studio.youtube.com/channel/UCMlXUUlgGZVLT7kPLbRA2BA/videos/upload?d=ud&authuser=1 → `find` the hidden file input → `file_upload`.
   - Title = `youtube_title`; description = plan's YouTube text (pick the @TimeToProsperTv / creator mention from the suggestion list).
   - "Made for kids": the radio click via coordinates does not register — click `tp-yt-paper-radio-button` "Ne, vsebina ni
     namenjena otrokom" with javascript and check aria-checked=true. Category is already Gaming ("Igre").
   - Next ×3 → Vidnost: **Javen** → Objavi. Take the https://youtube.com/shorts/<id> link from the share dialog. Close the tab.
   - Submit on Content Rewards by pasting the link (YouTube posts do not appear in the panel list).
3d. INSTAGRAM natively through Claude in Chrome (Aleš's Chrome, signed in as bestclips.4you). Tested 2027-01-01 with 3 clips.
   - File: the clip's `tt_path` / `<id>_tt.mp4` (≤ 3.8 MB per upload) in the session's start folder (/home/claude). Too big or
     missing: `ffmpeg -vf scale=720:1280 -c:v libx264 -preset slow -b:v <fits 3.5 MB> -c:a aac -b:a 128k -movflags +faststart`.
   - Open https://www.instagram.com/bestclips.4you/reels/ → the header must say **bestclips.4you** and the newest reels must
     not already hold this clip (never post twice).
   - New post (+) → Post → "Create new post" dialog → `find` the file inputs → `file_upload` to the LAST hidden file input
     (origin https://www.instagram.com). Do not click "Select from computer".
   - Close "Video posts are now shared as reels" with OK if it shows. Crop icon (bottom left of the preview) → **9:16** → Next.
   - Edit step: "Sound on" must be on → Next (may be off-screen: click it by `find` ref).
   - Caption: the plan's Instagram text on ONE line, hashtags at the end. For a mention type `@name`, pick the real (verified)
     account from the list, then type the rest. Read account name + caption on a screenshot, then click **Share** ONCE.
   - Wait for "Your reel has been shared." (30-60 s). If unsure, look at the profile; never click Share a second time blindly.
   - Link: newest item on /bestclips.4you/reels/ → `https://www.instagram.com/reel/<code>/`. Submit on Content Rewards (step 4)
     within 30 minutes; the panel lists the new reel, check that only the right post is ticked.
   - Login, CAPTCHA, "try again later" or an action block: stop Instagram for this slot, report it, carry on with the rest.
4b. YOUTUBE: upload EVERY clip natively in Chrome (Aleš decided 2026-12-31), also when one has already gone out that day.
   The old "1 post per day" was an answer Buffer passed on (2026-12-27); native uploads in YouTube Studio were never tested against it.
   PREP: do not set `youtube_skip: true` any more. Ignore old notes about "the day's single YouTube post".
   Order in a slot: Instagram + TikTok, submit both on Content Rewards, then YouTube, then submit its link (each within 30 minutes).
   If YouTube STUDIO ITSELF says the daily upload limit is reached: stop YouTube, do not retry, do not use another channel,
   account or tool to get past it. Write `youtube_limit: "<date time>: <exact message>"` in the plan notes, skip YouTube until
   the next day (later slots check the notes of the last 24 h first) and tell Aleš the exact message.
   CHANNEL CHECK (Aleš asked again 2026-12-31): before the upload AND right before Objavi read the channel name from the page.
   It must be **peak moments gt6**. If it is another one (Chrome's default is Jon Zupančič): switch with ?authuser=1 or the account
   switcher to the already signed-in right account, then read the name again. Never publish on a wrong channel. If the right
   account is not signed in, skip YouTube and report it (never type a password).
5. Update the plan entry (`status: posted`, links, submitted true/false) on the results branch.
6. Short report (SendUserMessage + PushNotification), in Slovenian: what was posted, links, submitted or not.
   Slot 3 also summarises the whole night.

## Mode REVIEW (weekly, Sunday)
1. Push `triggers/metrics.txt` (any new content) → wait for `results/metrics/<UTC date>/metrics.json`.
2. Join it with `results/plan/*.json` (by externalLink) and Content Rewards status (approved / rejected,
   with the reasons, from https://contentrewards.com/c/submissions in the built-in browser if available).
3. Find what works: by platform, creator/campaign, clip length, hook style, posting slot, layout.
   Also flag platforms stuck at 0 views and campaigns that rejected clips (and why).
4. Rewrite `insights.md` (max ~40 lines: concrete do/don't rules for PREP) and commit to main.
4b. TikTok numbers: Buffer reports 0 for TikTok, so read real views per video in Claude in Chrome at
   https://www.tiktok.com/tiktokstudio/content (Aleš's Chrome is signed in) when the extension is reachable.
5. Report to Aleš in Slovenian: views per platform, best clip, what changes next week, anything he must do.

## Hard rules
- ALWAYS check you are on the right account/channel before every upload AND again right before clicking publish
  (Aleš asked 2026-12-30): YouTube = channel **peak moments gt6** (UCMlXUUlgGZVLT7kPLbRA2BA), TikTok = **@bestclips.4you**,
  Instagram = **bestclips.4you**. Read the name from the page (javascript/find),
  not from memory. If it is any other account or channel (e.g. Jon Zupančič), do NOT post: switch with ?authuser=1 /
  the account switcher if that account is already signed in (never type a password), otherwise skip that platform and report it.
- Never delete or edit a published post (campaigns claw back payouts). Never repost the same clip.
- Never type passwords, keys or verification codes; never solve CAPTCHAs. If a login is needed, stop and report.
- Never join a new campaign or accept terms on your own — propose it in the report instead.
- No bots, no fake engagement, no posting from other accounts.
- If anything is uncertain about a clip's compliance, do not post it.
