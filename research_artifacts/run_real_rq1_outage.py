import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

TOXIPROXY_URL = "http://localhost:8474"
GATEWAY_URL = "http://localhost:8080"
AUTH_HEADER = "Basic " + base64.b64encode(b"admin:admin").decode()

def http_req(url, method="GET", data=None, headers=None, timeout=5):
    hdrs = headers or {}
    body = json.dumps(data).encode() if data is not None else None
    if data is not None and "Content-Type" not in hdrs:
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return 0, str(e)

def set_proxy_enabled(enabled: bool):
    status, _ = http_req(
        f"{TOXIPROXY_URL}/proxies/redis_proxy",
        method="POST",
        data={"enabled": enabled},
    )
    print(f"  Set redis_proxy enabled={enabled} -> status={status}")

def start_app_with_mode(mode):
    env = os.environ.copy()
    env["SPRING_DATA_REDIS_HOST"] = "toxiproxy"
    env["SPRING_DATA_REDIS_PORT"] = "26379"
    env["SPRING_DATA_REDIS_TIMEOUT"] = "500ms"
    env["GATEWAY_RATELIMIT_FALLBACK_MODE"] = mode
    env["GATEWAY_REDIS_TIMEOUT_MS"] = "500"
    subprocess.run(["docker", "compose", "up", "-d", "--force-recreate", "app"], env=env, check=True)
    for _ in range(45):
        s, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", timeout=2)
        if s in (200, 401):
            return
        time.sleep(1)
    raise RuntimeError(f"App failed in mode={mode}")

def create_key(owner_id, tier):
    s, body = http_req(
        f"{GATEWAY_URL}/admin/api-keys",
        method="POST",
        data={"ownerId": owner_id, "tier": tier, "scopes": ["read"]},
        headers={"Authorization": AUTH_HEADER},
    )
    assert s == 201
    return json.loads(body)["apiKey"]

def main():
    outage_results = {}
    for idx, mode in enumerate(["FAIL_CLOSED", "FAIL_OPEN", "LOCAL_FALLBACK"]):
        print(f"\n=== Hard Outage Test: {mode} ===")
        set_proxy_enabled(True)
        start_app_with_mode(mode)

        # Warm auth cache with a STARTER key (60 rpm, burst 10)
        key = create_key(8100 + idx, "STARTER")
        s0, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", headers={"X-API-Key": key})
        print(f"  Warmup status={s0}")

        # Disable proxy -> instant connection refused
        set_proxy_enabled(False)
        t0 = time.perf_counter()
        counts = {}
        latencies = []
        for _ in range(25):
            r0 = time.perf_counter()
            code, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", headers={"X-API-Key": key}, timeout=5)
            latencies.append((time.perf_counter() - r0) * 1000.0)
            counts[str(code)] = counts.get(str(code), 0) + 1
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        set_proxy_enabled(True)
        # Recovery check
        rec_s, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", headers={"X-API-Key": key})

        outage_results[mode] = {
            "counts": counts,
            "total_elapsed_ms": round(elapsed_ms, 2),
            "median_latency_ms": round(sorted(latencies)[len(latencies)//2], 2),
            "recovery_status": rec_s,
        }
        print(f"  Counts: {counts}, elapsed={elapsed_ms:.1f}ms, recovery={rec_s}")

    with open("rq1_real_hard_outage.json", "w") as f:
        json.dump(outage_results, f, indent=2)
    print("\nSaved rq1_real_hard_outage.json")

if __name__ == "__main__":
    main()
