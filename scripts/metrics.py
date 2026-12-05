"""Pull per-post metrics for every published post of the clipping Buffer account.

Writes out/metrics.json: [{id, service, externalLink, sentAt, text, metrics: {name: value}}].
"""
import json
import os
import urllib.request

KEY = os.environ["BUFFER_API_KEY"]
os.makedirs("out", exist_ok=True)


def gql(query, variables=None):
    req = urllib.request.Request(
        "https://api.buffer.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


org = gql("query { account { organizations { id } } }")["data"]["account"]["organizations"][0]["id"]
Q = """query($input: PostsInput!, $after: String) { posts(first: 50, after: $after, input: $input) {
  edges { node { id channelService externalLink sentAt status text metrics { name type value } } }
  pageInfo { hasNextPage endCursor } } }"""
posts, after = [], None
inp = {"organizationId": org, "filter": {"status": ["sent"]}}
for _ in range(20):
    r = gql(Q, {"input": inp, "after": after})
    if r.get("errors") and "filter" in inp:
        print("filter rejected, retrying without:", r["errors"][:1])
        inp = {"organizationId": org}
        continue
    if r.get("errors"):
        print(json.dumps(r["errors"])[:2000])
        break
    conn = r["data"]["posts"]
    for e in conn["edges"]:
        n = e["node"]
        if n.get("status") not in (None, "sent"):
            continue
        posts.append({"id": n["id"], "service": n["channelService"], "externalLink": n["externalLink"],
                      "sentAt": n["sentAt"], "text": (n["text"] or "")[:200],
                      "metrics": {m["name"]: m["value"] for m in (n.get("metrics") or [])}})
    if not conn["pageInfo"]["hasNextPage"]:
        break
    after = conn["pageInfo"]["endCursor"]
json.dump(posts, open("out/metrics.json", "w"), indent=1)
print(len(posts), "posts")
