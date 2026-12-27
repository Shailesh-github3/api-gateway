import json
import os
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, "raw")
FIG_DIR = os.path.join(os.path.dirname(BASE_DIR), "paper_figures")
os.makedirs(FIG_DIR, exist_ok=True)

WARMUP_S = 5.0
ENTITLEMENT_RPM = {"STARTER": 60.0, "PRO": 600.0}

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9,
    "axes.titlesize": 9.5,
    "axes.labelsize": 8.5,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 7.5,
    "figure.dpi": 300,
})

def parse_k6_per_tenant(path: str):
    rows = []
    with open(path, "r") as f:
        for line in f:
            obj = json.loads(line)
            if obj.get("type") == "Point" and obj.get("metric") == "http_req_duration":
                d = obj["data"]
                tags = d.get("tags", {})
                rows.append({
                    "time": pd.to_datetime(d["time"]),
                    "duration_ms": float(d["value"]),
                    "status": str(tags.get("status", "0")),
                    "tenant": str(tags.get("tenant", "UNKNOWN")),
                })
    df = pd.DataFrame(rows)
    t0 = df["time"].min()
    df["sec"] = (df["time"] - t0).dt.total_seconds()
    # Exclude warm-up window
    df = df[df["sec"] >= WARMUP_S].copy()
    duration_s = max(1.0, df["sec"].max() - WARMUP_S)
    return df, duration_s

def summarize_tenant(df_t: pd.DataFrame, tenant: str, duration_s: float):
    offered = len(df_t)
    accepted = int((df_t["status"] == "200").sum())
    rejected_429 = int((df_t["status"] == "429").sum())
    other_err = offered - accepted - rejected_429
    rps_offered = offered / duration_s
    rps_accepted = accepted / duration_s
    rpm_accepted = rps_accepted * 60.0
    quota_util = min(1.0, rpm_accepted / ENTITLEMENT_RPM[tenant]) if accepted > 0 else 0.0
    lat = df_t["duration_ms"]
    return {
        "offered": offered,
        "accepted_200": accepted,
        "rejected_429": rejected_429,
        "other_err": other_err,
        "rejection_pct": round(100.0 * rejected_429 / offered, 2) if offered else 0.0,
        "offered_rps": round(rps_offered, 2),
        "accepted_rps": round(rps_accepted, 2),
        "quota_util_ratio": round(rpm_accepted / ENTITLEMENT_RPM[tenant], 4),
        "capped_norm_alloc": round(quota_util, 4),
        "p50_ms": round(float(lat.median()), 2) if offered else 0.0,
        "p95_ms": round(float(lat.quantile(0.95)), 2) if offered else 0.0,
        "p99_ms": round(float(lat.quantile(0.99)), 2) if offered else 0.0,
    }

def jains_index(allocs):
    arr = np.array(allocs, dtype=float)
    denom = len(arr) * np.sum(arr ** 2)
    return round(float((np.sum(arr) ** 2) / denom), 4) if denom > 0 else 0.0

def parse_mem_mb(mem_str: str) -> float:
    first = mem_str.split("/")[0].strip()
    m = re.match(r"([0-9.]+)\s*([A-Za-z]+)", first)
    if not m:
        return 0.0
    val, unit = float(m.group(1)), m.group(2).lower()
    if "gib" in unit or "gb" in unit:
        return val * 1024.0
    if "mib" in unit or "mb" in unit:
        return val
    if "kib" in unit or "kb" in unit:
        return val / 1024.0
    return val

def summarize_docker_stats(csv_path: str):
    df = pd.read_csv(csv_path)
    df["cpu"] = pd.to_numeric(df["cpu_perc"], errors="coerce")
    df["mem_mb"] = df["mem_usage"].apply(parse_mem_mb)
    out = {}
    for c, sub in df.groupby("container"):
        out[c] = {
            "samples": len(sub),
            "cpu_avg_pct": round(float(sub["cpu"].mean()), 2),
            "cpu_peak_pct": round(float(sub["cpu"].max()), 2),
            "mem_avg_mb": round(float(sub["mem_mb"].mean()), 2),
            "mem_peak_mb": round(float(sub["mem_mb"].max()), 2),
        }
    return out

def main():
    scenarios = [
        "scenario_a_baseline",
        "scenario_b_normal",
        "scenario_c_noisy_run1",
        "scenario_c_noisy_run2",
        "scenario_c_noisy_run3",
    ]
    results = {}
    for sc in scenarios:
        df, dur = parse_k6_per_tenant(os.path.join(RAW_DIR, f"{sc}.json"))
        s_sum = summarize_tenant(df[df["tenant"] == "STARTER"], "STARTER", dur)
        p_sum = summarize_tenant(df[df["tenant"] == "PRO"], "PRO", dur)
        j_val = jains_index([s_sum["quota_util_ratio"], p_sum["quota_util_ratio"]])
        d_stats = summarize_docker_stats(os.path.join(RAW_DIR, f"{sc}_docker_stats.csv"))
        results[sc] = {"duration_s": round(dur, 2), "STARTER": s_sum, "PRO": p_sum, "jains_fairness": j_val, "docker_stats": d_stats}

    results["idle_stats"] = summarize_docker_stats(os.path.join(RAW_DIR, "idle_docker_stats.csv"))
    results["recovery_stats"] = summarize_docker_stats(os.path.join(RAW_DIR, "recovery_docker_stats.csv"))

    # Aggregate 3 noisy runs
    noisy_runs = [results[f"scenario_c_noisy_run{i}"] for i in (1, 2, 3)]
    results["noisy_mean"] = {
        "STARTER_accepted_rps_mean": round(float(np.mean([r["STARTER"]["accepted_rps"] for r in noisy_runs])), 2),
        "STARTER_rejection_pct_mean": round(float(np.mean([r["STARTER"]["rejection_pct"] for r in noisy_runs])), 2),
        "PRO_accepted_rps_mean": round(float(np.mean([r["PRO"]["accepted_rps"] for r in noisy_runs])), 2),
        "PRO_p99_ms_mean": round(float(np.mean([r["PRO"]["p99_ms"] for r in noisy_runs])), 2),
        "jains_fairness_mean": round(float(np.mean([r["jains_fairness"] for r in noisy_runs])), 4),
    }

    # p99 overhead vs Scenario A
    base_pro_p99 = results["scenario_a_baseline"]["PRO"]["p99_ms"]
    norm_pro_p99 = results["scenario_b_normal"]["PRO"]["p99_ms"]
    noisy_pro_p99 = results["noisy_mean"]["PRO_p99_ms_mean"]
    results["p99_overhead"] = {
        "baseline_pro_p99_ms": base_pro_p99,
        "normal_pro_p99_ms": norm_pro_p99,
        "normal_overhead_pct": round(100.0 * (norm_pro_p99 - base_pro_p99) / base_pro_p99, 2),
        "noisy_pro_p99_ms": noisy_pro_p99,
        "noisy_overhead_pct": round(100.0 * (noisy_pro_p99 - base_pro_p99) / base_pro_p99, 2),
    }

    with open(os.path.join(BASE_DIR, "noisy_neighbor_summary.json"), "w") as f:
        json.dump(results, f, indent=2)

    # Generate 4 figures
    # Fig 5: Throughput (Offered vs Accepted, includes Scenario D)
    d_path = os.path.join(RAW_DIR, "scenario_d_unthrottled_noisy.json")
    has_d = os.path.exists(d_path)
    if has_d:
        df_d, dur_d = parse_k6_per_tenant(d_path)
        d_sta = summarize_tenant(df_d[df_d["tenant"] == "STARTER"], "STARTER", dur_d)
        d_pro = summarize_tenant(df_d[df_d["tenant"] == "PRO"], "PRO", dur_d)
        labels_f5 = ["Baseline A\n(n=1)", "Normal B\n(n=1)", "Noisy C1–C3\n(Mean 3 Runs)", "Noisy Off D\n(n=1)"]
        s_off = [results["scenario_a_baseline"]["STARTER"]["offered_rps"], results["scenario_b_normal"]["STARTER"]["offered_rps"], np.mean([r["STARTER"]["offered_rps"] for r in noisy_runs]), d_sta["offered_rps"]]
        s_acc = [results["scenario_a_baseline"]["STARTER"]["accepted_rps"], results["scenario_b_normal"]["STARTER"]["accepted_rps"], results["noisy_mean"]["STARTER_accepted_rps_mean"], d_sta["accepted_rps"]]
        p_acc = [results["scenario_a_baseline"]["PRO"]["accepted_rps"], results["scenario_b_normal"]["PRO"]["accepted_rps"], results["noisy_mean"]["PRO_accepted_rps_mean"], d_pro["accepted_rps"]]
        x5 = np.arange(4)
    else:
        labels_f5 = ["Baseline\n(No Limiter)", "Normal\nMulti-Tenant", "Noisy\n(Mean 3 Runs)"]
        s_off = [results["scenario_a_baseline"]["STARTER"]["offered_rps"], results["scenario_b_normal"]["STARTER"]["offered_rps"], np.mean([r["STARTER"]["offered_rps"] for r in noisy_runs])]
        s_acc = [results["scenario_a_baseline"]["STARTER"]["accepted_rps"], results["scenario_b_normal"]["STARTER"]["accepted_rps"], results["noisy_mean"]["STARTER_accepted_rps_mean"]]
        p_acc = [results["scenario_a_baseline"]["PRO"]["accepted_rps"], results["scenario_b_normal"]["PRO"]["accepted_rps"], results["noisy_mean"]["PRO_accepted_rps_mean"]]
        x5 = np.arange(3)
    fig, ax = plt.subplots(figsize=(6.0, 2.8))
    w = 0.25
    ax.bar(x5 - w, s_off, width=w, label="STARTER Offered", color="#ff9896")
    ax.bar(x5, s_acc, width=w, label="STARTER Accepted (200)", color="#d62728")
    ax.bar(x5 + w, p_acc, width=w, label="PRO Accepted (200)", color="#1f77b4")
    ax.set_xticks(x5)
    ax.set_xticklabels(labels_f5)
    ax.set_ylabel("Throughput (req/s)")
    ax.set_title("Per-Tenant Throughput Under Normal and Noisy-Neighbor Traffic")
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax.legend(loc="upper left", ncol=2, frameon=True)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig5_nn_throughput.png"), dpi=300)
    plt.close()

    # Fig 6: PRO p50/p95/p99 latency comparison (includes Scenario D, no clipping)
    fig, ax = plt.subplots(figsize=(6.0, 2.9))
    if has_d:
        labels_f6 = ["Baseline A\n(Limiter Off)", "Normal B\n(Limiter On)", "Noisy C1–C3\n(Mean 3 Runs)", "Noisy Off D\n(Limiter Off, n=1)"]
        p50s = [results["scenario_a_baseline"]["PRO"]["p50_ms"], results["scenario_b_normal"]["PRO"]["p50_ms"], np.mean([r["PRO"]["p50_ms"] for r in noisy_runs]), d_pro["p50_ms"]]
        p95s = [results["scenario_a_baseline"]["PRO"]["p95_ms"], results["scenario_b_normal"]["PRO"]["p95_ms"], np.mean([r["PRO"]["p95_ms"] for r in noisy_runs]), d_pro["p95_ms"]]
        p99s = [results["scenario_a_baseline"]["PRO"]["p99_ms"], results["scenario_b_normal"]["PRO"]["p99_ms"], results["noisy_mean"]["PRO_p99_ms_mean"], d_pro["p99_ms"]]
        x6 = np.arange(4)
    else:
        labels_f6 = ["Baseline\n(No Limiter)", "Normal\nMulti-Tenant", "Noisy\n(Mean 3 Runs)"]
        p50s = [results["scenario_a_baseline"]["PRO"]["p50_ms"], results["scenario_b_normal"]["PRO"]["p50_ms"], np.mean([r["PRO"]["p50_ms"] for r in noisy_runs])]
        p95s = [results["scenario_a_baseline"]["PRO"]["p95_ms"], results["scenario_b_normal"]["PRO"]["p95_ms"], np.mean([r["PRO"]["p95_ms"] for r in noisy_runs])]
        p99s = [results["scenario_a_baseline"]["PRO"]["p99_ms"], results["scenario_b_normal"]["PRO"]["p99_ms"], results["noisy_mean"]["PRO_p99_ms_mean"]]
        x6 = np.arange(3)
    b1 = ax.bar(x6 - w, p50s, width=w, label="PRO p50", color="#2ca02c")
    b2 = ax.bar(x6, p95s, width=w, label="PRO p95", color="#ff7f0e")
    b3 = ax.bar(x6 + w, p99s, width=w, label="PRO p99", color="#9467bd")
    for bars in (b1, b2, b3):
        ax.bar_label(bars, fmt="%.1f", padding=1.5, fontsize=6.5)
    ax.set_xticks(x6)
    ax.set_xticklabels(labels_f6)
    ax.set_ylabel("Latency (ms)")
    ax.set_title("Well-Behaved PRO Tenant Tail Latency (p50 / p95 / p99)")
    ax.set_ylim(0, max(p99s) * 1.18)
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax.legend(loc="upper left", ncol=3, frameon=True)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig6_nn_latency.png"), dpi=300)
    plt.close()

    # Fig 7: Uncapped SLA-normalized Jain's Fairness Index (J_unc, includes A and D)
    fig, ax = plt.subplots(figsize=(6.0, 2.7))
    j_labels = ["Base A\n(n=1)", "Normal B\n(n=1)", "Noisy R1", "Noisy R2", "Noisy R3"]
    j_vals = [results["scenario_a_baseline"]["jains_fairness"], results["scenario_b_normal"]["jains_fairness"], results["scenario_c_noisy_run1"]["jains_fairness"], results["scenario_c_noisy_run2"]["jains_fairness"], results["scenario_c_noisy_run3"]["jains_fairness"]]
    j_colors = ["#7f7f7f", "#1f77b4", "#2ca02c", "#2ca02c", "#2ca02c"]
    if has_d:
        d_junc = jains_index([d_sta["quota_util_ratio"], d_pro["quota_util_ratio"]])
        j_labels.append("Noisy Off D\n(n=1)")
        j_vals.append(d_junc)
        j_colors.append("#d62728")
    bars_j = ax.bar(j_labels, j_vals, width=0.5, color=j_colors)
    ax.bar_label(bars_j, fmt="%.4f", padding=1.5, fontsize=6.8)
    ax.set_ylim(0, 1.15)
    ax.axhline(1.0, color="#111111", linestyle="--", linewidth=1.0, label="Ideal (1.0)")
    ax.set_ylabel("Uncapped Jain's Index ($J_{unc}$)")
    ax.set_title("Uncapped SLA Fairness ($J_{unc}$; C1–C3 ~47% PRO demand: 0.464–0.470)", fontsize=8.5)
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax.legend(loc="lower left", frameon=True)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig7_jain_fairness.png"), dpi=300)
    plt.close()

    # Fig 8: Docker CPU & Memory (representative Noisy R1 + Noisy Off D)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.8))
    stages = ["Idle", "Baseline A\n(n=1)", "Normal B\n(n=1)", "Noisy R1", "Recovery"]
    keys = ["idle_stats", "scenario_a_baseline", "scenario_b_normal", "scenario_c_noisy_run1", "recovery_stats"]
    d_stats_path = os.path.join(RAW_DIR, "scenario_d_unthrottled_noisy_docker_stats.csv")
    if os.path.exists(d_stats_path):
        results["scenario_d_stats"] = summarize_docker_stats(d_stats_path)
        stages = ["Idle", "Baseline A\n(n=1)", "Normal B\n(n=1)", "Noisy R1", "Noisy Off D\n(n=1)", "Recovery"]
        keys = ["idle_stats", "scenario_a_baseline", "scenario_b_normal", "scenario_c_noisy_run1", "scenario_d_stats", "recovery_stats"]
    def get_stat(k, cont, field):
        d = results[k] if k in ("idle_stats", "recovery_stats", "scenario_d_stats") else results[k]["docker_stats"]
        return d.get(cont, {}).get(field, 0.0)
    sx = np.arange(len(stages))
    ax1.plot(sx, [get_stat(k, "api-gateway-app", "cpu_avg_pct") for k in keys], marker="o", label="Gateway Avg CPU%")
    ax1.plot(sx, [get_stat(k, "api-gateway-redis", "cpu_avg_pct") for k in keys], marker="s", label="Redis Avg CPU%")
    ax1.set_xticks(sx); ax1.set_xticklabels(stages, rotation=15)
    ax1.set_ylabel("CPU Usage (%)"); ax1.set_title("(a) Container CPU Usage")
    ax1.grid(True, linestyle="--", alpha=0.4); ax1.legend(frameon=True)

    ax2.plot(sx, [get_stat(k, "api-gateway-app", "mem_avg_mb") for k in keys], marker="o", label="Gateway Avg Mem")
    ax2.plot(sx, [get_stat(k, "api-gateway-redis", "mem_avg_mb") for k in keys], marker="s", label="Redis Avg Mem")
    ax2.set_xticks(sx); ax2.set_xticklabels(stages, rotation=15)
    ax2.set_ylabel("Memory Usage (MiB)"); ax2.set_title("(b) Container Memory Usage")
    ax2.grid(True, linestyle="--", alpha=0.4); ax2.legend(frameon=True)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig8_resource_footprint.png"), dpi=300)
    plt.close()

    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()
