import json
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, "raw")
FIG_DIR = os.path.join(os.path.dirname(BASE_DIR), "paper_figures")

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

def parse_k6(path):
    rows = []
    with open(path) as f:
        for line in f:
            o = json.loads(line)
            if o.get("type") == "Point" and o.get("metric") == "http_req_duration":
                d = o["data"]
                tags = d.get("tags", {})
                rows.append({
                    "time": pd.to_datetime(d["time"]),
                    "duration_ms": float(d["value"]),
                    "status": str(tags.get("status", "0")),
                    "error_code": str(tags.get("error_code", "")),
                })
    df = pd.DataFrame(rows)
    t0 = df["time"].min()
    df["sec"] = (df["time"] - t0).dt.total_seconds()
    return df

def summarize_window(sub):
    n = len(sub)
    c200 = int((sub["status"] == "200").sum())
    c429 = int((sub["status"] == "429").sum())
    c500 = int((sub["status"] == "500").sum())
    c503 = int((sub["status"] == "503").sum())
    c0 = int((sub["status"] == "0").sum())
    other = n - (c200 + c429 + c500 + c503 + c0)
    avail = round(100.0 * c200 / n, 2) if n else 0.0
    lat = sub["duration_ms"]
    return {
        "n": n,
        "http_200": c200,
        "http_429": c429,
        "http_500": c500,
        "http_503": c503,
        "conn_timeout_0": c0,
        "other": other,
        "availability_pct": avail,
        "p50_ms": round(float(lat.median()), 2) if n else 0.0,
        "p95_ms": round(float(lat.quantile(0.95)), 2) if n >= 20 else None,
        "p99_ms": round(float(lat.quantile(0.99)), 2) if n >= 50 else None,
    }

def main():
    modes = ["FAIL_CLOSED", "FAIL_OPEN", "LOCAL_FALLBACK"]
    colors = {"FAIL_CLOSED": "#d62728", "FAIL_OPEN": "#1f77b4", "LOCAL_FALLBACK": "#2ca02c"}
    labels = {"FAIL_CLOSED": "Fail-Closed (HTTP 503)", "FAIL_OPEN": "Fail-Open (Allow All)", "LOCAL_FALLBACK": "Local Caffeine Fallback"}

    summary = {}
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.8, 4.6), sharex=True)

    for mode in modes:
        runs = []
        dfs = []
        for r in (1, 2):
            df = parse_k6(os.path.join(RAW_DIR, f"rq1a_{mode.lower()}_run{r}.json"))
            dfs.append(df)
            base = summarize_window(df[df["sec"] < 15])
            fault = summarize_window(df[(df["sec"] >= 15) & (df["sec"] < 45)])
            rec = summarize_window(df[df["sec"] >= 45])
            runs.append({"run": r, "total_n": len(df), "baseline": base, "fault": fault, "recovery": rec})

        # Pooled across 2 runs for binned plot & aggregate summary
        all_df = pd.concat(dfs, ignore_index=True)
        all_df["bin"] = all_df["sec"].astype(int).clip(0, 59)
        all_df["ok"] = (all_df["status"] == "200").astype(int)
        binned = all_df.groupby("bin").agg(
            avail=("ok", lambda x: 100.0 * x.mean()),
            p95=("duration_ms", lambda x: np.percentile(x, 95)),
        ).reset_index()

        ax1.plot(binned["bin"], binned["avail"], marker="o", markersize=2.5, linewidth=1.4, color=colors[mode], label=labels[mode])
        ax2.plot(binned["bin"], binned["p95"], marker="s", markersize=2.5, linewidth=1.4, color=colors[mode], label=labels[mode])

        summary[mode] = {
            "runs": runs,
            "pooled_baseline": summarize_window(all_df[all_df["sec"] < 15]),
            "pooled_fault": summarize_window(all_df[(all_df["sec"] >= 15) & (all_df["sec"] < 45)]),
            "pooled_recovery": summarize_window(all_df[all_df["sec"] >= 45]),
        }

    for ax in (ax1, ax2):
        ax.axvspan(15, 45, color="#ffcccc", alpha=0.35, label="Redis Fault Window (3000 ms latency)")
        ax.grid(True, linestyle="--", alpha=0.4)

    ax1.set_ylabel("Availability (%)")
    ax1.set_ylim(-5, 108)
    ax1.set_title("RQ1a: Availability and p95 Latency (10 VUs, 30 s Fault Window)")
    ax1.legend(loc="lower left", ncol=2, frameon=True)

    ax2.set_ylabel("p95 Latency (ms)")
    ax2.set_xlabel("Elapsed Time (s)")
    ax2.set_xlim(0, 59)

    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig2_rq1_availability.png"), dpi=300)
    plt.close()

    with open(os.path.join(BASE_DIR, "rq1a_v2_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
