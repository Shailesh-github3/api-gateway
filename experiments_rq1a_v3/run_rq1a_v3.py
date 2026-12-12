import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

TOXIPROXY_URL = "http://localhost:8474"
GATEWAY_URL = "http://localhost:8080"
AUTH_HEADER = "Basic " + base64.b64encode(b"admin:admin").decode()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, "raw")
os.makedirs(RAW_DIR, exist_ok=True)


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
        s, body = http_req(f"{TOXIPROXY_URL}/proxies/redis_proxy/toxics")
        if s == 200:
            for t in json.loads(body):
                http_req(f"{TOXIPROXY_URL}/proxies/redis_proxy/toxics/{t['name']}", method="DELETE")
    except Exception as e:
        print(f"Warning clearing toxics: {e}", flush=True)


def inject_latency_toxic(latency_ms=3000):
    payload = {
        "name": "slow_redis",
        "type": "latency",
        "stream": "upstream",
        "toxicity": 1.0,
        "attributes": {"latency": latency_ms},
    }
    s, _ = http_req(f"{TOXIPROXY_URL}/proxies/redis_proxy/toxics", method="POST", data=payload)
    print(f"  Injected latency={latency_ms}ms -> status={s}", flush=True)


def start_app_with_mode(mode):
    env = os.environ.copy()
    env["SPRING_DATA_REDIS_HOST"] = "toxiproxy"
    env["SPRING_DATA_REDIS_PORT"] = "26379"
    env["SPRING_DATA_REDIS_TIMEOUT"] = "500ms"
    env["GATEWAY_RATELIMIT_FALLBACK_MODE"] = mode
    env["GATEWAY_RATELIMIT_ENABLED"] = "true"
    env["GATEWAY_REDIS_TIMEOUT_MS"] = "500"
    subprocess.run(["docker", "compose", "up", "-d", "--force-recreate", "app"], env=env, check=True)
    for _ in range(60):
        s, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", timeout=2)
        if s in (200, 401):
            print(f"  App ready in mode={mode}", flush=True)
            return
        time.sleep(1)
    raise RuntimeError(f"App failed to become ready in mode={mode}")


def create_enterprise_key(owner_id):
    s, body = http_req(
        f"{GATEWAY_URL}/admin/api-keys",
        method="POST",
        data={"ownerId": owner_id, "tier": "ENTERPRISE", "scopes": ["read"]},
        headers={"Authorization": AUTH_HEADER},
    )
    assert s == 201, f"Failed to create key: {s} {body}"
    return json.loads(body)["apiKey"]


def run_k6_60s(mode, run_idx, api_key):
    out_file = os.path.join(RAW_DIR, f"rq1a_{mode.lower()}_run{run_idx}.json")
    k6_path = os.path.join(RAW_DIR, "rq1a_v3_script.js")
    if os.path.exists(out_file):
        os.remove(out_file)

    k6_script = """import http from 'k6/http';
import { sleep } from 'k6';
export const options = { duration: '60s', vus: 10 };
const BASE_URL = __ENV.BASE_URL;
const API_KEY = __ENV.API_KEY;
export default function () {
  http.get(`${BASE_URL}/v1/example-resource`, {
    headers: { 'X-API-Key': API_KEY },
    timeout: '8000ms',
  });
  sleep(0.25);
}
"""
    with open(k6_path, "w") as f:
        f.write(k6_script)

    run_start_utc = datetime.now(timezone.utc).isoformat()
    proc = subprocess.Popen(
        ["k6", "run", "--out", f"json={out_file}", "-e", f"BASE_URL={GATEWAY_URL}", "-e", f"API_KEY={api_key}", k6_path],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    time.sleep(15)
    fault_start_utc = datetime.now(timezone.utc).isoformat()
    inject_latency_toxic(3000)
    time.sleep(30)
    fault_end_utc = datetime.now(timezone.utc).isoformat()
    clear_toxics()
    print(f"  Cleared toxic at t=45s (recovery)", flush=True)
    out, _ = proc.communicate(timeout=45)
    log_path = os.path.join(RAW_DIR, f"rq1a_{mode.lower()}_run{run_idx}.log")
    with open(log_path, "w") as lf:
        lf.write(out)
    meta_path = os.path.join(RAW_DIR, f"rq1a_{mode.lower()}_run{run_idx}_meta.json")
    with open(meta_path, "w") as mf:
        json.dump({
            "mode": mode,
            "run": run_idx,
            "run_start_utc": run_start_utc,
            "fault_start_utc": fault_start_utc,
            "fault_end_utc": fault_end_utc,
        }, mf, indent=2)
    print(f"  k6 finished for {mode} run {run_idx} (exit={proc.returncode})", flush=True)


def main():
    subprocess.run(["docker", "compose", "build", "app"], check=True)
    subprocess.run(["docker", "compose", "up", "-d", "postgres", "redis", "toxiproxy"], check=True)
    for mode in ["FAIL_CLOSED", "FAIL_OPEN", "LOCAL_FALLBACK"]:
        print(f"\n=== Running RQ1a v3 (5 runs x 60s, 10 VUs) for {mode} ===", flush=True)
        clear_toxics()
        start_app_with_mode(mode)
        for run_idx in range(1, 6):
            key = create_enterprise_key(7000 + run_idx)
            # 5-request warm-up outside measurement
            for _ in range(5):
                http_req(f"{GATEWAY_URL}/v1/example-resource", headers={"X-API-Key": key})
            run_k6_60s(mode, run_idx, key)
    print("\nAll RQ1a v3 (5 runs/mode) experiments complete!", flush=True)


if __name__ == "__main__":
    main()
