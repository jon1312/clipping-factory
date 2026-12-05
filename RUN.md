# Clipping factory – nightly run book

Owner: Aleš (reports in Slovenian). Posting account: **@bestclips.4you** (TikTok + Instagram) and YouTube channel **peak moments gt6** (Shorts).
Niche: GTA 6 streamer clips. Campaigns and their rules: `campaigns.json` (read it every run).
All heavy work runs on GitHub Actions; outputs land on the `results` branch (this session cannot read the
Actions API, so always poll `git ls-remote origin results` and fetch with
`git fetch --depth 1 origin +results:refs/remotes/origin/results`).

Batch id = the date the PREP run starts, `YYYYMMDD` in Europe/Ljubljana.

## Mode PREP (21:00)

1. Read `campaigns.json`, `results/state/used.json` (on results branch; may not exist) and the last `results/plan/*` files.
2. Check each campaign page on Content Rewards is still accepting clips and has budget (public page
   `https://contentrewards.com/c/campaigns/<cr_id>` — if the browser is not available, skip this check).
3. Write `triggers/analyze.txt` with `channels=<twitch channels of active campaigns, comma separated>`,
   `max_seconds=5400`, `batch=<batch>` and push to main. Twitch only (YouTube sources such as Foltyn are
   skipped until YouTube download is verified). Wait for `results/analyze/<batch>/analysis_<channel>.json`
   (poll every 60 s, up to 90 min).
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
5. For each clip decide the layout from a frame: `split` (facecam in a corner + gameplay) with facecam box
   fractions, or `full` (IRL / no facecam). To check: render once, look at frames, adjust and re-render.
6. Write `triggers/render.json` = `{"batch": "<batch>", "clips": [...]}` (fields documented in
   `scripts/render.py`; `banner` = campaign banner from `assets/` when the campaign has one) and push.
   Wait for `results/render/<batch>/` (poll 60 s, up to 60 min).
7. REVIEW every clip (fetch the mp4, extract frames at 0.5 s, 25 %, 50 %, 75 %, end-1 s and look at them):
   hook readable and centered, face visible (Brett campaign: Brett's face + banner required), captions on the
   seam and readable, no dead air, nothing banned, audio present. Fix + re-render at most 2 times; drop a clip
   that still fails. Never ship a clip you are not sure about.
8. Write `results/plan/<batch>.json` on the results branch:
   `{"batch", "clips": [{"id", "campaign", "cr_id", "video_url", "slot": 1|2|3, "texts": {"tiktok", "instagram", "youtube", "youtube_title"}, "status": "ready"}]}`
   - `video_url` = `https://raw.githubusercontent.com/jon1312/clipping-factory/results/results/render/<batch>/<id>.mp4`
   - Caption: line 1 = the campaign's required tag (`tag_first_line`, per platform if it is an object),
     line 2 = a short hook sentence in English, then 3–5 hashtags (#gta6 #gta6clips #<creator> #gaming #fyp).
     Unique caption per clip. No emojis spam, no links.
9. Add the chosen moments to `results/state/used.json` (`{"<vod_id>": [[start, end], ...]}`) and push.
10. Report to Aleš in Slovenian (SendUserMessage + PushNotification): which 3 clips, from which campaigns
    (optionally one short line with total Instagram views so far).

## Mode POST (slots: 00:23 = slot 1, 02:23 = slot 2, 03:23 = slot 3, Europe/Ljubljana)

Batch = yesterday's date (the PREP run started before midnight).
1. Fetch the results branch, read `results/plan/<batch>.json`, take the clip with this run's slot and
   `status: ready`. If none, report and stop.
2. Channel ids (second Buffer account, key is GitHub secret BUFFER_API_KEY):
   TikTok `6b0ef3238541f09ecb0b724f`, Instagram `6b0ef1ea8541f09ecb0b5fb8`, YouTube `6b142df48541f09ecb576ba4`.
   YouTube post = `{"service": "youtube", "channelId": "6b142df48541f09ecb576ba4", "text": <description: tag line + hook sentence + hashtags incl. #shorts>, "title": <youtube_title, max 90 chars, hook-style, includes the creator name and "GTA 6">}` (published as a public Short, category Gaming).
   Only post to platforms the campaign pays for (`campaigns.json` → platforms).
3. Write `triggers/post.json` (`draft: false`, `batch`, `clip_id`, `video_url`, `posts` with service,
   channelId, text) and push. Wait for `results/posts/<batch>/post_<clip_id>.json` (poll 30 s, up to 15 min).
4. As soon as each `externalLink` is there, submit it to Content Rewards **within 30 minutes of publishing**,
   in the built-in browser (Claude_Browser tools; Aleš is signed in with Google):
   open `https://contentrewards.com/c/campaigns/<cr_id>`, click **Submit clip**, paste the link (or pick the
   new post from the list the panel shows), tick "I've read the requirements…", click **Submit clip**,
   confirm it shows as submitted. If `externalLink` stays empty, open the panel anyway — it lists new posts
   from the linked accounts; pick the one just published.
5. Update the plan entry (`status: posted`, links, submitted true/false) on the results branch.
6. Short report (SendUserMessage + PushNotification), in Slovenian: what was posted, links, submitted or not.
   Slot 3 also summarises the whole night.

## Hard rules
- Never delete or edit a published post (campaigns claw back payouts). Never repost the same clip.
- Never type passwords, keys or verification codes; never solve CAPTCHAs. If a login is needed, stop and report.
- Never join a new campaign or accept terms on your own — propose it in the report instead.
- No bots, no fake engagement, no posting from other accounts.
- If anything is uncertain about a clip's compliance, do not post it.
