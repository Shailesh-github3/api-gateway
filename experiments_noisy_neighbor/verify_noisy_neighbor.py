"""Independent pure-Python verification of noisy-neighbor metrics (no pandas/numpy)."""
import json
import math
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, "raw")

def percentile(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    idx = (len(sorted_vals) - 1) * q
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] * (hi - idx) + sorted_vals[hi] * (idx - lo)

def verify_scenario(name):
    path = os.path.join(RAW_DIR, f"{name}.json")
    pts = []
    with open(path) as f:
        for line in f:
            obj = json.loads(line)
            if obj.get("type") == "Point" and obj.get("metric") == "http_req_duration":
                d = obj["data"]
                pts.append((d["time"], float(d["value"]), d["tags"].get("status"), d["tags"].get("tenant")))
    # Sort by ISO timestamp string
    pts.sort(key=lambda x: x[0])
    # Verify counts & percentiles independently
    from datetime import datetime
    t0 = datetime.fromisoformat(pts[0][0])
    filtered = [p for p in pts if (datetime.fromisoformat(p[0]) - t0).total_seconds() >= 5.0]
    dur = max(1.0, (datetime.fromisoformat(filtered[-1][0]) - t0).total_seconds() - 5.0)
    out = {}
    for tenant, rpm in (("STARTER", 60.0), ("PRO", 600.0)):
        sub = [p for p in filtered if p[3] == tenant]
        lats = sorted(p[1] for p in sub)
        acc = sum(1 for p in sub if str(p[2]) == "200")
        norm = min(1.0, (acc / dur * 60.0) / rpm)
        out[tenant] = {
            "count": len(sub),
            "acc": acc,
            "p99": round(percentile(lats, 0.99), 2),
            "norm": round(norm, 4),
        }
    x1, x2 = out["STARTER"]["norm"], out["PRO"]["norm"]
    j = round(((x1 + x2) ** 2) / (2.0 * (x1 ** 2 + x2 ** 2)), 4) if (x1 + x2) > 0 else 0.0
    out["jains"] = j
    return out

def main():
    with open(os.path.join(BASE_DIR, "noisy_neighbor_summary.json")) as f:
        primary = json.load(f)
    for sc in ["scenario_a_baseline", "scenario_b_normal", "scenario_c_noisy_run1", "scenario_c_noisy_run2", "scenario_c_noisy_run3"]:
        ind = verify_scenario(sc)
        assert ind["STARTER"]["acc"] == primary[sc]["STARTER"]["accepted_200"], f"Mismatch STARTER acc in {sc}"
        assert ind["PRO"]["acc"] == primary[sc]["PRO"]["accepted_200"], f"Mismatch PRO acc in {sc}"
        assert abs(ind["jains"] - primary[sc]["jains_fairness"]) <= 0.001, f"Mismatch Jain in {sc}"
        print(f"[VERIFIED] {sc}: STARTER_200={ind['STARTER']['acc']}, PRO_200={ind['PRO']['acc']}, PRO_p99={ind['PRO']['p99']}ms, Jain={ind['jains']}")

if __name__ == "__main__":
    main()
