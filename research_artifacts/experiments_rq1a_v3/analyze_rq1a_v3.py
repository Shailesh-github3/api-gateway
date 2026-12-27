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
                end_ts = pd.to_datetime(d["time"])
                dur_ms = float(d["value"])
                start_ts = end_ts - pd.to_timedelta(dur_ms, unit="ms")
                rows.append({
                    "start_ts": start_ts,
                    "end_ts": end_ts,
                    "duration_ms": dur_ms,
                    "status": str(tags.get("status", "0")),
                })
    df = pd.DataFrame(rows)
    t0 = df["start_ts"].min()
    df["start_s"] = (df["start_ts"] - t0).dt.total_seconds()
    df["end_s"] = (df["end_ts"] - t0).dt.total_seconds()
    return df


def classify_requests(df):
    # Predeclared rule:
    # BASELINE: end_s < 15.0
    # IN_FAULT (steady-state): start_s >= 16.0 and end_s < 44.0
    # CROSS_START: start_s < 16.0 and end_s >= 15.0 and end_s < 44.0
    # CROSS_RECOVERY: start_s < 45.0 and end_s >= 44.0
    # RECOVERY: start_s >= 45.0
    conds = [
        df["end_s"] < 15.0,
        (df["start_s"] >= 16.0) & (df["end_s"] < 44.0),
        (df["start_s"] < 16.0) & (df["end_s"] >= 15.0) & (df["end_s"] < 44.0),
        (df["start_s"] < 45.0) & (df["end_s"] >= 44.0),
        df["start_s"] >= 45.0,
    ]
    labels = ["BASELINE", "IN_FAULT", "CROSS_START", "CROSS_RECOVERY", "RECOVERY"]
    df["window"] = np.select(conds, labels, default="OTHER")
    return df


def summarize(sub):
    n = len(sub)
    c200 = int((sub["status"] == "200").sum())
    c429 = int((sub["status"] == "429").sum())
    c503 = int((sub["status"] == "503").sum())
    c0 = int((sub["status"] == "0").sum())
    avail = round(100.0 * c200 / n, 2) if n else 0.0
    lat = sub["duration_ms"]
    return {
        "n": n,
        "http_200": c200,
        "http_429": c429,
        "http_503": c503,
        "timeout_0": c0,
        "availability_pct": avail,
        "p50_ms": round(float(lat.median()), 2) if n else 0.0,
        "p95_ms": round(float(lat.quantile(0.95)), 2) if n else 0.0,
        "p99_ms": round(float(lat.quantile(0.99)), 2) if n else 0.0,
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
        for r in range(1, 6):
            df = classify_requests(parse_k6(os.path.join(RAW_DIR, f"rq1a_{mode.lower()}_run{r}.json")))
            dfs.append(df)
            runs.append({
                "run": r,
                "total_n": len(df),
                "baseline": summarize(df[df["window"] == "BASELINE"]),
                "in_fault": summarize(df[df["window"] == "IN_FAULT"]),
                "cross_start": summarize(df[df["window"] == "CROSS_START"]),
                "cross_recovery": summarize(df[df["window"] == "CROSS_RECOVERY"]),
                "recovery": summarize(df[df["window"] == "RECOVERY"]),
            })

        all_df = pd.concat(dfs, ignore_index=True)
        all_df["bin"] = all_df["end_s"].astype(int).clip(0, 59)
        all_df["ok"] = (all_df["status"] == "200").astype(int)
        binned = all_df.groupby("bin").agg(
            avail=("ok", lambda x: 100.0 * x.mean()),
            p95=("duration_ms", lambda x: np.percentile(x, 95)),
        ).reset_index()

        ax1.plot(binned["bin"], binned["avail"], marker="o", markersize=2.5, linewidth=1.4, color=colors[mode], label=labels[mode])
        ax2.plot(binned["bin"], binned["p95"], marker="s", markersize=2.5, linewidth=1.4, color=colors[mode], label=labels[mode])

        in_fault_avails = [r["in_fault"]["availability_pct"] for r in runs]
        summary[mode] = {
            "runs": runs,
            "run_in_fault_avail_mean": round(float(np.mean(in_fault_avails)), 2),
            "run_in_fault_avail_std": round(float(np.std(in_fault_avails, ddof=1)), 2),
            "pooled_baseline": summarize(all_df[all_df["window"] == "BASELINE"]),
            "pooled_in_fault": summarize(all_df[all_df["window"] == "IN_FAULT"]),
            "pooled_cross_start": summarize(all_df[all_df["window"] == "CROSS_START"]),
            "pooled_cross_recovery": summarize(all_df[all_df["window"] == "CROSS_RECOVERY"]),
            "pooled_recovery": summarize(all_df[all_df["window"] == "RECOVERY"]),
        }

    for ax in (ax1, ax2):
        ax.axvspan(15, 45, color="#ffdddd", alpha=0.35)
        ax.axvline(15, color="#aa0000", linestyle="--", linewidth=0.9)
        ax.axvline(45, color="#006600", linestyle="--", linewidth=0.9)
        ax.grid(True, linestyle=":", alpha=0.5)

    ax1.set_ylabel("Availability (%)")
    ax1.set_ylim(-5, 108)
    ax1.set_title("RQ1a: 10-VU Redis 3000 ms Latency Degradation (5 Runs/Mode)")
    ax1.legend(loc="lower right", ncol=3, frameon=True)
    ax2.axhline(8000, color="#333333", linestyle="--", linewidth=1.0, label="k6 Timeout (8000 ms)")
    ax2.set_ylabel("p95 Latency (ms)")
    ax2.set_xlabel("Elapsed Time (s) [Fault Window: 15-45 s]")
    ax2.legend(loc="upper right", fontsize=7, frameon=True)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig2_rq1_availability.png"), dpi=300)
    plt.close(fig)

    out_json = os.path.join(BASE_DIR, "rq1a_v3_summary.json")
    with open(out_json, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Saved {out_json}")
    for m, s in summary.items():
        print(f"  {m}: mean_avail={s['run_in_fault_avail_mean']}% (std={s['run_in_fault_avail_std']}%), pooled_in_fault={s['pooled_in_fault']}")


if __name__ == "__main__":
    main()
