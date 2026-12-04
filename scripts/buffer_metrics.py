"""Read-only: fetch Buffer metrics for every post the factory published (results/posts/*/post_*.json).
Writes out/buffer_metrics.json. Never prints the API key."""
import glob, json, os, urllib.request

KEY = os.environ["BUFFER_API_KEY"]
Q = """query($id: PostId!) { post(input: {id: $id}) { id channelService externalLink sentAt
  metricsUpdatedAt metrics { type value } } }"""


def gql(query, variables):
    req = urllib.request.Request("https://api.buffer.com/graphql",
                                 data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


out = []
for f in sorted(glob.glob("results/posts/2*/post_*.json")):
    d = json.load(open(f))
    for r in d.get("results", []):
        pid = r.get("post_id")
        if not pid:
            continue
        res = gql(Q, {"id": pid})
        out.append({"batch": f.split("/")[2], "clip_id": d.get("clip_id"), "service": r.get("service"),
                    "post_id": pid, "link": r.get("externalLink"), "resp": res})
os.makedirs("out", exist_ok=True)
json.dump(out, open("out/buffer_metrics.json", "w"), indent=1)
print("posts queried:", len(out))
