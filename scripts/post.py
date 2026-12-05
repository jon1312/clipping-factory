"""Stage 3: publish one rendered clip through Buffer and wait for the live post links.

Reads triggers/post.json:
{"batch": "20261201", "clip_id": "c1", "video_url": "https://raw.githubusercontent.com/...mp4",
 "draft": false,
 "posts": [{"service": "tiktok", "channelId": "...", "text": "..."},
           {"service": "instagram", "channelId": "...", "text": "..."},
           {"service": "youtube", "channelId": "...", "text": "...", "title": "..."}]}
Writes out/post_<clip_id>.json with Buffer post ids, status and externalLink per service.
"""
import json
import os
import time
import urllib.request

KEY = os.environ["BUFFER_API_KEY"]
cfg = json.load(open("triggers/post.json"))
os.makedirs("out", exist_ok=True)


def gql(query, variables=None):
    req = urllib.request.Request(
        "https://api.buffer.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


CREATE = """mutation($input: CreatePostInput!) { createPost(input: $input) {
  ... on PostActionSuccess { post { id status externalLink } }
  ... on MutationError { message } } }"""
GET = """query($input: PostInput!) { post(input: $input) { id status externalLink sentAt
  error { message } } }"""

results = []
for p in cfg["posts"]:
    inp = {"channelId": p["channelId"], "text": p["text"], "schedulingType": "automatic",
           "mode": "shareNow", "assets": [{"video": {"url": cfg["video_url"],
                                                    "metadata": {"thumbnailOffset": 1500}}}]}
    if cfg.get("draft"):
        inp["saveToDraft"] = True
        inp["mode"] = "addToQueue"
    if p["service"] == "instagram":
        inp["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True}}
        if p.get("first_comment"):
            inp["metadata"]["instagram"]["firstComment"] = p["first_comment"]
    elif p["service"] == "youtube":
        inp["metadata"] = {"youtube": {"type": "short", "title": p.get("title", p["text"][:90]),
                                       "categoryId": "20", "privacy": "public"}}
    try:
        r = gql(CREATE, {"input": inp})
    except Exception as exc:
        r = {"exception": str(exc)}
    print(p["service"], json.dumps(r), flush=True)
    post = (((r.get("data") or {}).get("createPost")) or {}).get("post")
    results.append({"service": p["service"], "create": r, "post_id": post and post["id"]})

# poll until every published post has its live link (max ~12 min)
if not cfg.get("draft"):
    deadline = time.time() + 720
    while time.time() < deadline:
        pending = False
        for res in results:
            if not res["post_id"] or res.get("externalLink") or res.get("final_error"):
                continue
            try:
                g = gql(GET, {"input": {"id": res["post_id"]}})
                post = (g.get("data") or {}).get("post") or {}
            except Exception as exc:
                post = {"poll_exception": str(exc)}
            res["status"] = post.get("status")
            res["externalLink"] = post.get("externalLink")
            if post.get("error"):
                res["final_error"] = post["error"]
            if not res["externalLink"] and not res.get("final_error"):
                pending = True
        json.dump({"clip_id": cfg["clip_id"], "results": results},
                  open(f"out/post_{cfg['clip_id']}.json", "w"), indent=1)
        if not pending:
            break
        time.sleep(20)
json.dump({"clip_id": cfg["clip_id"], "results": results},
          open(f"out/post_{cfg['clip_id']}.json", "w"), indent=1)
print(json.dumps(results, indent=1))
