"""Lista grupos de modificadores y modificadores de Fudo (solo lectura)."""
import json, os, sys, urllib.request, urllib.error
API = "https://api.fu.do/v1alpha1"
def req(url, data=None, token=None):
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    if token: h["Authorization"] = "Bearer " + token
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=60) as f: return json.load(f)
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode()[:300]}
tok = req("https://auth.fu.do/api", {"apiKey": os.environ["FUDO_API_KEY"].strip(), "apiSecret": os.environ["FUDO_API_SECRET"].strip()})["token"]
for path in ["product-modifiers-groups", "productModifiersGroups", "product-modifiers", "productModifiers", "modifiers"]:
    d = req(f"{API}/{path}?page%5Bsize%5D=500", token=tok)
    print("=====", path)
    if "error" in d: print(d); continue
    for x in d.get("data", []):
        a = x.get("attributes", {})
        rel = {k: (v.get("data") if isinstance(v, dict) else v) for k, v in (x.get("relationships") or {}).items()}
        print(x.get("type"), x.get("id"), json.dumps(a, ensure_ascii=False)[:300], json.dumps(rel)[:300])
