import json
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

os.makedirs("paper_figures", exist_ok=True)
plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "figure.dpi": 300,
})

def parse_k6_ndjson(path):
    reqs = []
    with open(path, "r") as f:
        for line in f:
            obj = json.loads(line)
            if obj.get("type") == "Point" and obj.get("metric") == "http_req_duration":
                data = obj["data"]
                tags = data.get("tags", {})
                reqs.append({
                    "time": pd.to_datetime(data["time"]),
                    "duration_ms": float(data["value"]),
                    "status": str(tags.get("status", "0")),
                })
    df = pd.DataFrame(reqs)
    t0 = df["time"].min()
    df["sec"] = (df["time"] - t0).dt.total_seconds()
    df["ok"] = (df["status"] == "200").astype(int)
    return df

def analyze_rq1():
    modes = ["FAIL_CLOSED", "FAIL_OPEN", "LOCAL_FALLBACK"]
    colors = {"FAIL_CLOSED": "#d62728", "FAIL_OPEN": "#1f77b4", "LOCAL_FALLBACK": "#2ca02c"}
    labels = {"FAIL_CLOSED": "Fail-Closed (HTTP 503)", "FAIL_OPEN": "Fail-Open (Allow All)", "LOCAL_FALLBACK": "Local Caffeine Fallback"}

    summary = {}
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.8, 4.6), sharex=True)

    for mode in modes:
        df = parse_k6_ndjson(f"rq1_real_{mode.lower()}.json")
        df["bin"] = df["sec"].astype(int).clip(0, 29)

        base = df[df["sec"] < 10]
        fault = df[(df["sec"] >= 10) & (df["sec"] < 20)]
        rec = df[df["sec"] >= 20]

        summary[mode] = {
            "total_reqs": len(df),
            "baseline_avail_pct": round(100.0 * base["ok"].mean(), 2),
            "fault_avail_pct": round(100.0 * fault["ok"].mean(), 2),
            "recovery_avail_pct": round(100.0 * rec["ok"].mean(), 2),
            "fault_p50_ms": round(float(fault["duration_ms"].median()), 2),
            "fault_p95_ms": round(float(fault["duration_ms"].quantile(0.95)), 2),
            "baseline_p50_ms": round(float(base["duration_ms"].median()), 2),
            "status_counts_fault": fault["status"].value_counts().to_dict(),
        }

        binned = df.groupby("bin").agg(avail=("ok", lambda x: 100.0 * x.mean()), p95=("duration_ms", lambda x: np.percentile(x, 95))).reset_index()
        ax1.plot(binned["bin"], binned["avail"], marker="o", markersize=3, linewidth=1.6, color=colors[mode], label=labels[mode])
        ax2.plot(binned["bin"], binned["p95"], marker="s", markersize=3, linewidth=1.6, color=colors[mode], label=labels[mode])

    for ax in (ax1, ax2):
        ax.axvspan(10, 20, color="#ffcccc", alpha=0.35, label="Redis Fault Window (3000 ms latency)")
        ax.grid(True, linestyle="--", alpha=0.4)

    ax1.set_ylabel("Availability (%)")
    ax1.set_ylim(-5, 108)
    ax1.set_title("RQ1: Gateway Availability and p95 Latency Under Redis Fault Injection")
    ax1.legend(loc="lower left", ncol=2, frameon=True)

    ax2.set_ylabel("p95 Latency (ms)")
    ax2.set_xlabel("Elapsed Time (s)")
    ax2.set_xlim(0, 29)

    plt.tight_layout()
    plt.savefig("paper_figures/fig2_rq1_availability.png", dpi=300)
    plt.close()
    return summary

def analyze_rq2a():
    df = pd.read_csv("rq2a_real_timing.csv")
    summary = {}
    for method in ["String.equals()", "MessageDigest.isEqual()"]:
        sub = df[df["method"] == method]
        early = sub[sub["mismatch_pos"] == 0]["ns_per_op"]
        late = sub[sub["mismatch_pos"] == 63]["ns_per_op"]
        t_stat, p_val = stats.ttest_ind(early, late, equal_var=False)
        pooled_sd = np.sqrt((early.var(ddof=1) + late.var(ddof=1)) / 2.0)
        cohen_d = (late.mean() - early.mean()) / pooled_sd if pooled_sd > 0 else 0.0
        rho, sp_p = stats.spearmanr(sub["mismatch_pos"], sub["ns_per_op"])
        summary[method] = {
            "overall_mean_ns": round(float(sub["ns_per_op"].mean()), 3),
            "overall_median_ns": round(float(sub["ns_per_op"].median()), 3),
            "overall_std_ns": round(float(sub["ns_per_op"].std()), 3),
            "pos0_median_ns": round(float(early.median()), 3),
            "pos63_median_ns": round(float(late.median()), 3),
            "pos0_mean_ns": round(float(early.mean()), 3),
            "pos63_mean_ns": round(float(late.mean()), 3),
            "welch_t": round(float(t_stat), 4),
            "welch_p": float(p_val),
            "cohens_d": round(float(cohen_d), 4),
            "spearman_rho": round(float(rho), 4),
            "spearman_p": float(sp_p),
        }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.8, 2.9))
    for ax, method, color in [
        (ax1, "String.equals()", "#d62728"),
        (ax2, "MessageDigest.isEqual()", "#1f77b4"),
    ]:
        sub = df[df["method"] == method]
        grp = sub.groupby("mismatch_pos")["ns_per_op"].agg(
            med="median",
            q25=lambda x: np.percentile(x, 25),
            q75=lambda x: np.percentile(x, 75),
        ).reset_index()
        ax.plot(grp["mismatch_pos"], grp["med"], marker="o", color=color, linewidth=1.8, label="Median")
        ax.fill_between(grp["mismatch_pos"], grp["q25"], grp["q75"], color=color, alpha=0.2, label="IQR (25th-75th)")
        ax.set_title(method)
        ax.set_xlabel("Mismatch Character Position")
        ax.set_ylabel("Execution Time (ns/op)")
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.legend(loc="upper left", frameon=True)

    plt.tight_layout()
    plt.savefig("paper_figures/fig3_rq2a_timing.png", dpi=300)
    plt.close()
    return summary

def analyze_rq2b():
    scales = [100, 10000, 1000000]
    scale_labels = ["100", "10K", "1M"]
    hit_summary = {}
    for sc in scales:
        df = parse_k6_ndjson(f"rq2b_real_hit_{sc}.json")
        hit_summary[str(sc)] = {
            "count": len(df),
            "p50_ms": round(float(df["duration_ms"].median()), 2),
            "p95_ms": round(float(df["duration_ms"].quantile(0.95)), 2),
            "mean_ms": round(float(df["duration_ms"].mean()), 2),
            "rps": round(len(df) / 10.0, 2),
        }

    miss_df = pd.read_csv("rq2b_real_miss.csv")
    miss_summary = {}
    for sc in scales:
        sub = miss_df[miss_df["scale"] == sc]["latency_ms"]
        miss_summary[str(sc)] = {
            "count": len(sub),
            "p50_ms": round(float(sub.median()), 2),
            "p95_ms": round(float(sub.quantile(0.95)), 2),
            "mean_ms": round(float(sub.mean()), 2),
        }

    pg_df = pd.read_csv("rq2b_real_pg_explain.csv")
    pg_summary = {}
    for sc in scales:
        sub = pg_df[pg_df["scale"] == sc]
        pg_summary[str(sc)] = {
            "index_scan_mean_ms": round(float(sub["index_scan_ms"].mean()), 3),
            "index_scan_median_ms": round(float(sub["index_scan_ms"].median()), 3),
            "seq_scan_mean_ms": round(float(sub["seq_scan_ms"].mean()), 3),
            "seq_scan_median_ms": round(float(sub["seq_scan_ms"].median()), 3),
        }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.8, 3.0))
    x = np.arange(len(scales))
    w = 0.35

    hit_p50 = [hit_summary[str(s)]["p50_ms"] for s in scales]
    miss_p50 = [miss_summary[str(s)]["p50_ms"] for s in scales]
    ax1.bar(x - w/2, hit_p50, width=w, color="#1f77b4", label="Redis Cache Hit (p50)")
    ax1.bar(x + w/2, miss_p50, width=w, color="#ff7f0e", label="DB Index Lookup Miss (p50)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(scale_labels)
    ax1.set_xlabel("Provisioned API Keys")
    ax1.set_ylabel("End-to-End Latency (ms)")
    ax1.set_title("(a) Gateway Request Latency")
    ax1.set_ylim(0, 48)
    ax1.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax1.legend(loc="upper left", frameon=True)

    idx_ms = [pg_summary[str(s)]["index_scan_median_ms"] for s in scales]
    seq_ms = [pg_summary[str(s)]["seq_scan_median_ms"] for s in scales]
    ax2.bar(x - w/2, idx_ms, width=w, color="#2ca02c", label="B-Tree Index Scan")
    ax2.bar(x + w/2, seq_ms, width=w, color="#d62728", label="Sequential Full-Table Scan")
    ax2.set_yscale("log")
    ax2.set_xticks(x)
    ax2.set_xticklabels(scale_labels)
    ax2.set_xlabel("Provisioned API Keys")
    ax2.set_ylabel("PostgreSQL Query Time (ms, log)")
    ax2.set_title("(b) PostgreSQL Lookup Time")
    ax2.set_ylim(0.05, 350)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax2.legend(loc="upper left", frameon=True)

    plt.tight_layout()
    plt.savefig("paper_figures/fig4_rq2b_scale.png", dpi=300)
    plt.close()

    return {"hit": hit_summary, "miss": miss_summary, "pg_explain": pg_summary}

def main():
    with open("rq1_real_leakage.json", "r") as f:
        leakage = json.load(f)
    results = {
        "rq1": analyze_rq1(),
        "rq1_leakage": leakage,
        "rq2a": analyze_rq2a(),
        "rq2b": analyze_rq2b(),
    }
    with open("real_analysis_summary.json", "w") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()
