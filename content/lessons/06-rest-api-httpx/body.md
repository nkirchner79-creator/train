# REST API automation with httpx

## Auth

Three distinct auth shapes you'll meet in 2026 enterprise APIs — don't conflate them:

**DNAC / Catalyst Center** — bearer token in `X-Auth-Token`:
1. POST basic-auth credentials to `/dna/system/api/v1/auth/token`
2. Receive bearer token in the JSON body (`{"Token": "..."}`)
3. Send `X-Auth-Token: <token>` on every subsequent request
4. Refresh after 1 hour

**vManage / SD-WAN Manager** — session cookie + CSRF token (NOT bearer):
1. POST form-encoded credentials to `/j_security_check`
2. Receive `JSESSIONID` cookie
3. GET `/dataservice/client/token` to obtain `X-XSRF-TOKEN`
4. Send both on subsequent calls. (Newer 20.x releases also expose JWT via `/jwt/login` — separate path)

**NetBox** — long-lived API token (no expiry by default):
1. Generate via UI under user profile → API tokens, or POST to `/api/users/tokens/`
2. Send `Authorization: Token <token>` on every request

**Rate limits**: DNAC throttles at ~5 req/s/endpoint, vManage at 60 req/min, NetBox configurable. Always check `Retry-After` header on 429.

`httpx.Client` is the right primitive — bind base_url + auth + headers once and reuse:

```python
import httpx

with httpx.Client(
    base_url="https://dnac.example.com",
    verify=False,                       # lab only — production: verify="/etc/ssl/ca.pem"
    timeout=30.0,
    headers={"Content-Type": "application/json"},
) as client:
    auth = client.post("/dna/system/api/v1/auth/token",
                       auth=("admin", "password"))
    auth.raise_for_status()
    token = auth.json()["Token"]
    client.headers["X-Auth-Token"] = token

    devices = client.get("/dna/intent/api/v1/network-device").json()
```

`raise_for_status()` is the first line after every request. Without it you'll silently process error responses as if they were data.

## Pagination

DNAC and most enterprise APIs use offset/limit pagination. The shape:

```python
results = []
offset, limit = 1, 500          # DNAC quirk: offset is 1-indexed
while True:
    r = client.get("/dna/intent/api/v1/network-device",
                   params={"offset": offset, "limit": limit})
    r.raise_for_status()
    page = r.json().get("response", [])
    results.extend(page)
    if len(page) < limit:
        break
    offset += limit
```

Some APIs (NetBox) expose `next` URL — follow it directly:

```python
url = "/api/dcim/devices/?limit=100"
while url:
    r = client.get(url); r.raise_for_status()
    payload = r.json()
    results.extend(payload["results"])
    url = payload["next"]
```

## Errors

Production retry policy in 4 bullets:

- **Retry only on transient codes:** 429, 502, 503, 504. Don't retry 4xx (4xx is your bug, not a transient failure). Retry 5xx selectively.
- **Exponential backoff with jitter:** `delay = (2 ** attempt + random.uniform(0, 1))`. Caps at ~60s.
- **Cap attempts at 5.** Beyond that you're masking infrastructure rot.
- **Log every failure with status + body + correlation_id.** Enterprise APIs return correlation IDs in headers (`X-Request-ID`, `X-Correlation-ID`); persist them so support can trace.

Use `httpx.Client(event_hooks=...)` to centralize this:

```python
def log_response(r):
    r.read()
    if r.status_code >= 400:
        cid = r.headers.get("X-Correlation-ID", "?")
        logger.warning("HTTP %d %s correlation=%s body=%s",
                       r.status_code, r.url, cid, r.text[:500])

client = httpx.Client(event_hooks={"response": [log_response]})
```

## Reference

- `vendor/cisco-dnac-pyats/dnac_trigger.py` — concrete REST-against-DNAC example bundled with this repo (Apache-2.0, Cisco)
- httpx docs: https://www.python-httpx.org/
- **`tenacity`** retry library — every production codebase uses this instead of hand-rolling: https://tenacity.readthedocs.io/
- Cisco Catalyst Center authentication doc: https://developer.cisco.com/docs/catalyst-center/authentication/
- NetBox API docs: https://docs.netbox.dev/
