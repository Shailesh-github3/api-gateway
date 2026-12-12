import base64
import csv
import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request

GATEWAY_URL = "http://localhost:8080"
AUTH_HEADER = "Basic " + base64.b64encode(b"admin:admin").decode()
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(OUT_DIR, "raw")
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

def start_stack(ratelimit_enabled: bool):
    env = os.environ.copy()
    env["SPRING_DATA_REDIS_HOST"] = "redis"
    env["SPRING_DATA_REDIS_PORT"] = "6379"
    env["GATEWAY_RATELIMIT_FALLBACK_MODE"] = "FAIL_CLOSED"
    env["GATEWAY_RATELIMIT_ENABLED"] = "true" if ratelimit_enabled else "false"
    subprocess.run(["docker", "compose", "up", "-d", "--force-recreate", "app"], env=env, check=True)
    for _ in range(60):
        s, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", timeout=2)
        if s in (200, 401):
            print(f"Gateway ready (ratelimit_enabled={ratelimit_enabled})")
            return
        time.sleep(1)
    raise RuntimeError("Gateway did not become ready")

def create_key(owner_id: int, tier: str) -> str:
    s, body = http_req(
        f"{GATEWAY_URL}/admin/api-keys",
        method="POST",
        data={"ownerId": owner_id, "tier": tier, "scopes": ["read"]},
        headers={"Authorization": AUTH_HEADER},
    )
    assert s == 201, f"Key creation failed: {s} {body}"
    return json.loads(body)["apiKey"]

def sample_docker_stats(scenario_name: str, stop_event: threading.Event, out_csv: str):
    containers = ["api-gateway-app", "api-gateway-redis", "api-gateway-db"]
    rows = []
    while not stop_event.is_set():
        ts = time.time()
        res = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{.Name}},{{.CPUPerc}},{{.MemUsage}},{{.MemPerc}}"] + containers,
            capture_output=True, text=True
        )
        for line in res.stdout.strip().splitlines():
            parts = line.split(",")
            if len(parts) == 4:
                rows.append({
                    "scenario": scenario_name,
                    "timestamp": round(ts, 3),
                    "container": parts[0],
                    "cpu_perc": parts[1].replace("%", "").strip(),
                    "mem_usage": parts[2].strip(),
                    "mem_perc": parts[3].replace("%", "").strip(),
                })
        time.sleep(1.0)
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scenario", "timestamp", "container", "cpu_perc", "mem_usage", "mem_perc"])
        w.writeheader()
        w.writerows(rows)

def write_k6_script(path: str, starter_sleep: float, starter_vus: int, pro_sleep: float, pro_vus: int, warmup_s: int = 5, measure_s: int = 30):
    total_s = warmup_s + measure_s
    script = f"""import http from 'k6/http';
import {{ sleep }} from 'k6';

export const options = {{
  scenarios: {{
    starter: {{
      executor: 'constant-vus',
      vus: {starter_vus},
      duration: '{total_s}s',
      exec: 'starterTraffic',
    }},
    pro: {{
      executor: 'constant-vus',
      vus: {pro_vus},
      duration: '{total_s}s',
      exec: 'proTraffic',
    }},
  }},
}};

const BASE_URL = __ENV.BASE_URL;
const STARTER_KEY = __ENV.STARTER_KEY;
const PRO_KEY = __ENV.PRO_KEY;

export function starterTraffic() {{
  http.get(`${{BASE_URL}}/v1/example-resource`, {{
    headers: {{ 'X-API-Key': STARTER_KEY }},
    tags: {{ tenant: 'STARTER' }},
    timeout: '5000ms',
  }});
  sleep({starter_sleep});
}}

export function proTraffic() {{
  http.get(`${{BASE_URL}}/v1/example-resource`, {{
    headers: {{ 'X-API-Key': PRO_KEY }},
    tags: {{ tenant: 'PRO' }},
    timeout: '5000ms',
  }});
  sleep({pro_sleep});
}}
"""
    with open(path, "w") as f:
        f.write(script)

def run_scenario(name: str, starter_sleep: float, starter_vus: int, pro_sleep: float, pro_vus: int, starter_key: str, pro_key: str):
    print(f"\n=== Running {name} ===")
    k6_path = os.path.join(RAW_DIR, f"{name}.js")
    ndjson_path = os.path.join(RAW_DIR, f"{name}.json")
    stats_path = os.path.join(RAW_DIR, f"{name}_docker_stats.csv")

    write_k6_script(k6_path, starter_sleep, starter_vus, pro_sleep, pro_vus)
    if os.path.exists(ndjson_path):
        os.remove(ndjson_path)

    stop_evt = threading.Event()
    t = threading.Thread(target=sample_docker_stats, args=(name, stop_evt, stats_path), daemon=True)
    t.start()

    try:
        subprocess.run(
            ["k6", "run", "--out", f"json={ndjson_path}", "-e", f"BASE_URL={GATEWAY_URL}",
             "-e", f"STARTER_KEY={starter_key}", "-e", f"PRO_KEY={pro_key}", k6_path],
            check=True
        )
    finally:
        stop_evt.set()
        t.join(timeout=5)
    print(f"Completed {name}: {ndjson_path}, {stats_path}")

def main():
    # Build updated app image with gateway.ratelimit.enabled support
    subprocess.run(["docker", "compose", "build", "app"], check=True)
    subprocess.run(["docker", "compose", "up", "-d", "postgres", "redis"], check=True)

    # 1. Idle resource baseline (10s)
    start_stack(ratelimit_enabled=True)
    idle_stop = threading.Event()
    idle_stats = os.path.join(RAW_DIR, "idle_docker_stats.csv")
    t_idle = threading.Thread(target=sample_docker_stats, args=("idle", idle_stop, idle_stats), daemon=True)
    t_idle.start()
    time.sleep(10)
    idle_stop.set()
    t_idle.join(timeout=5)

    # 2. Scenario A: Unthrottled baseline (rate limiting disabled)
    start_stack(ratelimit_enabled=False)
    s_key_a = create_key(5001, "STARTER")
    p_key_a = create_key(5002, "PRO")
    run_scenario("scenario_a_baseline", starter_sleep=2.0, starter_vus=1, pro_sleep=0.2, pro_vus=1, starter_key=s_key_a, pro_key=p_key_a)

    # 3. Scenario B: Normal multi-tenant traffic (rate limiting enabled, both within quota)
    start_stack(ratelimit_enabled=True)
    s_key_b = create_key(5003, "STARTER")
    p_key_b = create_key(5004, "PRO")
    run_scenario("scenario_b_normal", starter_sleep=2.0, starter_vus=1, pro_sleep=0.2, pro_vus=1, starter_key=s_key_b, pro_key=p_key_b)

    # 4. Scenarios C & D: 3 independent Noisy-Neighbor runs (STARTER floods at 4 VUs / 0.1s sleep)
    for run_idx in range(1, 4):
        start_stack(ratelimit_enabled=True)
        s_key_n = create_key(5010 + run_idx * 2, "STARTER")
        p_key_n = create_key(5011 + run_idx * 2, "PRO")
        run_scenario(f"scenario_c_noisy_run{run_idx}", starter_sleep=0.1, starter_vus=4, pro_sleep=0.2, pro_vus=1, starter_key=s_key_n, pro_key=p_key_n)

    # 5. Recovery resource window (10s idle after noisy run 3)
    rec_stop = threading.Event()
    rec_stats = os.path.join(RAW_DIR, "recovery_docker_stats.csv")
    t_rec = threading.Thread(target=sample_docker_stats, args=("recovery", rec_stop, rec_stats), daemon=True)
    t_rec.start()
    time.sleep(10)
    rec_stop.set()
    t_rec.join(timeout=5)
    print("\nAll noisy-neighbor experiments complete!")

if __name__ == "__main__":
    main()
