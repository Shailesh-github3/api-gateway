import base64
import csv
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request

GATEWAY_URL = "http://localhost:8080"
AUTH_HEADER = "Basic " + base64.b64encode(b"admin:admin").decode()

def http_req(url, method="GET", data=None, headers=None, timeout=10):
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

def start_app_direct_redis():
    env = os.environ.copy()
    env["SPRING_DATA_REDIS_HOST"] = "redis"
    env["SPRING_DATA_REDIS_PORT"] = "6379"
    env["GATEWAY_RATELIMIT_FALLBACK_MODE"] = "FAIL_CLOSED"
    subprocess.run(["docker", "compose", "up", "-d", "--force-recreate", "app"], env=env, check=True)
    for _ in range(45):
        try:
            s, _ = http_req(f"{GATEWAY_URL}/admin/api-keys", headers={"Authorization": AUTH_HEADER}, timeout=2)
            if s == 200:
                print("App ready (direct Redis)")
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError("App failed to become ready")

def psql(sql):
    res = subprocess.run(
        ["docker", "exec", "api-gateway-db", "psql", "-U", "postgres", "-d", "gateway", "-t", "-A", "-c", sql],
        capture_output=True, text=True, check=True
    )
    return res.stdout.strip()

def create_enterprise_key():
    s, body = http_req(
        f"{GATEWAY_URL}/admin/api-keys",
        method="POST",
        data={"ownerId": 7777, "tier": "ENTERPRISE", "scopes": ["read"]},
        headers={"Authorization": AUTH_HEADER}
    )
    assert s == 201, f"Failed to create key: {s} {body}"
    return json.loads(body)["apiKey"]

def run_explain_ms(prefix, disable_index=False):
    prefix_sql = f"SELECT id, key_prefix, key_hash FROM api_keys WHERE key_prefix = '{prefix}';"
    if disable_index:
        cmd = f"SET enable_indexscan = off; SET enable_bitmapscan = off; EXPLAIN ANALYZE {prefix_sql}"
    else:
        cmd = f"EXPLAIN ANALYZE {prefix_sql}"
    out = psql(cmd)
    m = re.search(r"Execution Time:\s*([0-9.]+)\s*ms", out)
    return float(m.group(1)) if m else None

def main():
    start_app_direct_redis()
    # Reset simulated keys if any from prior runs
    psql("DELETE FROM api_keys WHERE key_prefix LIKE 'sk_sim_%' OR key_prefix LIKE 'sk_s%' OR key_prefix LIKE 'sk_live_0%';")
    ent_key = create_enterprise_key()
    ent_prefix = ent_key[:20]

    # Warm once
    s, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", headers={"X-API-Key": ent_key})
    assert s == 200

    k6_script = """
import http from 'k6/http';
import { check, sleep } from 'k6';
export const options = { duration: '10s', vus: 2 };
const BASE_URL = __ENV.BASE_URL;
const API_KEY = __ENV.API_KEY;
export default function () {
  const res = http.get(`${BASE_URL}/v1/example-resource`, { headers: { 'X-API-Key': API_KEY } });
  check(res, { 'status 200': (r) => r.status === 200 });
  sleep(0.05);
}
"""
    with open("load-tests/rq2b-real-tmp.js", "w") as f:
        f.write(k6_script)

    miss_rows = []
    pg_rows = []

    current_count = int(psql("SELECT COUNT(*) FROM api_keys;"))
    for target in [100, 10_000, 1_000_000]:
        if current_count < target:
            to_add = target - current_count
            start_idx = current_count + 1
            end_idx = target
            print(f"\nSeeding {to_add} rows to reach {target} api_keys...")
            # Use 20-char deterministic sequential prefixes ('sk_live_' + 12 hex digits)
            psql(
                f"INSERT INTO api_keys (owner_id, key_prefix, key_hash, tier, scopes, revoked) "
                f"SELECT (g % 10000) + 1, 'sk_live_' || lpad(to_hex(g), 12, '0'), md5(g::text) || md5((g+1)::text), 'STARTER', ARRAY['read'], false "
                f"FROM generate_series({start_idx}, {end_idx}) AS g ON CONFLICT DO NOTHING;"
            )
            psql("ANALYZE api_keys;")
            current_count = int(psql("SELECT COUNT(*) FROM api_keys;"))
        print(f"=== Scale: {current_count} rows ===")

        # 1. k6 Cache-Hit test
        out_file = f"rq2b_real_hit_{target}.json"
        if os.path.exists(out_file):
            os.remove(out_file)
        subprocess.run(
            ["k6", "run", "--out", f"json={out_file}", "-e", f"BASE_URL={GATEWAY_URL}", "-e", f"API_KEY={ent_key}", "load-tests/rq2b-real-tmp.js"],
            check=True
        )

        # 2. HTTP Cache-Miss test (30 samples, evicting only ent_prefix from Redis before each call)
        for i in range(30):
            subprocess.run(["docker", "exec", "api-gateway-redis", "redis-cli", "DEL", f"apikey:meta:{ent_prefix}"], stdout=subprocess.DEVNULL, check=True)
            t0 = time.perf_counter()
            code, _ = http_req(f"{GATEWAY_URL}/v1/example-resource", headers={"X-API-Key": ent_key})
            t1 = time.perf_counter()
            if code == 200:
                miss_rows.append({"scale": target, "sample": i, "latency_ms": round((t1 - t0) * 1000.0, 3)})

        # 3. PostgreSQL EXPLAIN ANALYZE (Index Scan vs Sequential Scan)
        for rep in range(10):
            idx_ms = run_explain_ms(ent_prefix, disable_index=False)
            seq_ms = run_explain_ms(ent_prefix, disable_index=True)
            pg_rows.append({"scale": target, "rep": rep, "index_scan_ms": idx_ms, "seq_scan_ms": seq_ms})

    with open("rq2b_real_miss.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scale", "sample", "latency_ms"])
        w.writeheader()
        w.writerows(miss_rows)

    with open("rq2b_real_pg_explain.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scale", "rep", "index_scan_ms", "seq_scan_ms"])
        w.writeheader()
        w.writerows(pg_rows)

    print("\nAll RQ2b real experiments complete!")

if __name__ == "__main__":
    main()
