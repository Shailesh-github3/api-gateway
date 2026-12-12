import json
import os
import subprocess
import time
import urllib.request
import urllib.error
import base64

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

def clear_toxics():
    try:
        status, body = http_req(f"{TOXIPROXY_URL}/proxies/redis_proxy/toxics")
        if status == 200:
            for t in json.loads(body):
                http_req(f"{TOXIPROXY_URL}/proxies/redis_proxy/toxics/{t['name']}", method="DELETE")
    except Exception as e:
        print(f"Warning clearing toxics: {e}")

def inject_latency_toxic(latency_ms=3000):
    payload = {
        "name": "slow_redis",
        "type": "latency",
        "stream": "upstream",
        "toxicity": 1.0,
        "attributes": {"latency": latency_ms}
    }
    status, body = http_req(f"{TOXIPROXY_URL}/proxies/redis_proxy/toxics", method="POST", data=payload)
    print(f"  Injected latency={latency_ms}ms -> status={status}")

def start_app_with_mode(mode):
    env = os.environ.copy()
    env["SPRING_DATA_REDIS_HOST"] = "toxiproxy"
    env["SPRING_DATA_REDIS_PORT"] = "26379"
    env["SPRING_DATA_REDIS_TIMEOUT"] = "500ms"
    env["GATEWAY_RATELIMIT_FALLBACK_MODE"] = mode
    env["GATEWAY_REDIS_TIMEOUT_MS"] = "500"
    subprocess.run(["docker", "compose", "up", "-d", "--force-recreate", "app"], env=env, check=True)
    for _ in range(45):
        try:
            status, _ = http_req(f"{GATEWAY_URL}/admin/api-keys", headers={"Authorization": AUTH_HEADER}, timeout=2)
            if status == 200:
                print(f"  App ready in mode={mode}")
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError(f"App failed to become ready in mode={mode}")

def create_key(owner_id, tier):
    status, body = http_req(
        f"{GATEWAY_URL}/admin/api-keys",
        method="POST",
        data={"ownerId": owner_id, "tier": tier, "scopes": ["read"]},
        headers={"Authorization": AUTH_HEADER}
    )
    assert status == 201, f"Failed to create key: {status} {body}"
    return json.loads(body)["apiKey"]

def run_k6_timeline(mode, api_key):
    out_file = f"rq1_real_{mode.lower()}.json"
    if os.path.exists(out_file):
        os.remove(out_file)

    k6_script = """
import http from 'k6/http';
import { check, sleep } from 'k6';
export const options = { duration: '30s', vus: 2 };
const BASE_URL = __ENV.BASE_URL;
const API_KEY = __ENV.API_KEY;
export default function () {
  const res = http.get(`${BASE_URL}/v1/example-resource`, {
    headers: { 'X-API-Key': API_KEY },
    timeout: '8000ms',
  });
  check(res, { 'status 200': (r) => r.status === 200 });
  sleep(0.25);
}
"""
    with open("load-tests/rq1-real-tmp.js", "w") as f:
        f.write(k6_script)

    proc = subprocess.Popen(
        ["k6", "run", "--out", f"json={out_file}", "-e", f"BASE_URL={GATEWAY_URL}", "-e", f"API_KEY={api_key}", "load-tests/rq1-real-tmp.js"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    time.sleep(10)
    inject_latency_toxic(3000)
    time.sleep(10)
    clear_toxics()
    print("  Cleared toxic (recovery phase)")
    out, _ = proc.communicate(timeout=30)
    print(f"  k6 finished for {mode} (exit={proc.returncode})")

def run_leakage_test(mode):
    # STARTER key: 60 rpm, burst 10
    key = create_key(9001, "STARTER")
    # Warm cache once while Redis is healthy
    s, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", headers={"X-API-Key": key})
    print(f"  Warmup request (1 token consumed from 10): status={s}")

    inject_latency_toxic(3000)
    counts = {}
    for _ in range(25):
        code, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", headers={"X-API-Key": key}, timeout=10)
        counts[str(code)] = counts.get(str(code), 0) + 1
    clear_toxics()
    print(f"  Leakage burst (25 reqs during Redis fault, STARTER burst=10) in {mode}: {counts}")
    return counts

def main():
    leakage_summary = {}
    for mode in ["FAIL_CLOSED", "FAIL_OPEN", "LOCAL_FALLBACK"]:
        print(f"\n=== Running RQ1 for mode: {mode} ===")
        clear_toxics()
        start_app_with_mode(mode)
        pro_key = create_key(1001, "PRO")
        run_k6_timeline(mode, pro_key)
        leakage_summary[mode] = run_leakage_test(mode)

    with open("rq1_real_leakage.json", "w") as f:
        json.dump(leakage_summary, f, indent=2)
    print("\nAll RQ1 real experiments complete! Leakage summary saved to rq1_real_leakage.json")

if __name__ == "__main__":
    main()
