import json
import matplotlib.pyplot as plt
import matplotlib.patches as patches

plt.rcParams.update({"font.family": "serif", "figure.dpi": 300})

def draw_architecture():
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    def box(x, y, w, h, text, fc="#eef4fb", ec="#1f4e79", lw=1.2, fs=8, bold=False):
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.1",
                                      facecolor=fc, edgecolor=ec, linewidth=lw)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color="#111111")

    def arrow(x1, y1, x2, y2, style="->", ls="-", color="#333333", lw=1.1):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle=style, linestyle=ls, color=color, lw=lw))

    # Client
    box(0.2, 3.3, 1.3, 1.0, "Client\nRequests\n(X-API-Key)", fc="#fff4e5", ec="#d97706", bold=True)

    # Filter chain container
    chain = patches.FancyBboxPatch((1.85, 2.75), 5.6, 2.1, boxstyle="round,pad=0.08,rounding_size=0.12",
                                   facecolor="#f8fafc", edgecolor="#1e3a8a", linewidth=1.4, linestyle="-")
    ax.add_patch(chain)
    ax.text(4.65, 4.65, "Spring Boot 4.1 API Gateway Filter Chain", ha="center", va="center",
            fontsize=8.5, fontweight="bold", color="#1e3a8a")

    box(2.0, 3.3, 1.65, 1.0, "ApiKeyAuthFilter\n(Cache-First + PreAuth\n+ Constant-Time Digest)\n[401 / 429]", fs=6.4)
    box(3.9, 3.3, 1.45, 1.0, "ScopeValidation\nFilter\n(Scope: read)\n[403]", fs=6.8)
    box(5.6, 3.3, 1.7, 1.0, "RateLimitFilter\n(Bucket4j CAS /\nFallback Modes)\n[429 / 503]", fs=6.8)

    # Controller + Async
    box(7.85, 3.3, 1.85, 1.0, "Protected Resource\n(/v1/**) +\n@Async UsageLogger\n(CallerRunsPolicy)", fc="#ecfdf5", ec="#047857", fs=7.2)

    # Bottom stores
    box(2.0, 0.45, 2.3, 1.25, "PostgreSQL 16 (Flyway)\napi_keys + tenants\nrate_limit_tiers\nusage_events + daily_rollup", fc="#ecfdf5", ec="#065f46", fs=7.2)
    box(4.75, 0.45, 2.2, 1.25, "Redis 7 (via Toxiproxy)\nMetadata Cache (60s TTL)\nTenant Buckets (ownerId)\nShedLock Rollup Lock", fc="#eff6ff", ec="#1d4ed8", fs=7.2)
    box(7.35, 0.45, 2.35, 1.25, "Fallback Modes on Fault\nFAIL_CLOSED -> HTTP 503\nFAIL_OPEN -> Allow (200)\nLOCAL_FALLBACK -> Caffeine", fc="#fef2f2", ec="#b91c1c", fs=7.2)

    arrow(1.5, 3.8, 2.0, 3.8)
    arrow(3.6, 3.8, 3.85, 3.8)
    arrow(5.35, 3.8, 5.6, 3.8)
    arrow(7.3, 3.8, 7.85, 3.8)

    # Filter to DB/Redis
    arrow(2.8, 3.3, 2.8, 1.7, ls="--", color="#065f46")
    arrow(3.2, 3.3, 5.2, 1.7, ls="-", color="#1d4ed8")
    arrow(6.2, 3.3, 5.85, 1.7, ls="-", color="#1d4ed8")
    arrow(6.8, 3.3, 8.2, 1.7, ls="--", color="#b91c1c")
    arrow(8.7, 3.3, 4.3, 1.05, ls=":", color="#047857")

    plt.tight_layout()
    plt.savefig("paper_figures/fig1_architecture.png", dpi=300)
    plt.close()

def draw_outage_burst():
    with open("rq1_real_hard_outage.json") as f:
        data = json.load(f)

    modes = ["FAIL_CLOSED", "FAIL_OPEN", "LOCAL_FALLBACK"]
    labels = ["Fail-Closed\n(HTTP 503)", "Fail-Open\n(Allow All)", "Local Caffeine\nFallback"]
    c200 = [data[m]["counts"].get("200", 0) for m in modes]
    c429 = [data[m]["counts"].get("429", 0) for m in modes]
    c503 = [data[m]["counts"].get("503", 0) for m in modes]

    fig, ax = plt.subplots(figsize=(5.2, 2.8))
    x = range(len(modes))
    ax.bar(x, c200, width=0.5, label="HTTP 200 (Admitted)", color="#2ca02c")
    ax.bar(x, c429, width=0.5, bottom=c200, label="HTTP 429 (Throttled)", color="#ff7f0e")
    bottom_503 = [a + b for a, b in zip(c200, c429)]
    ax.bar(x, c503, width=0.5, bottom=bottom_503, label="HTTP 503 (Rejected)", color="#d62728")
    ax.axhline(10, color="#111111", linestyle="--", linewidth=1.1, label="Configured Burst Quota (10)")

    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("Request Count (out of 25)", fontsize=8.5)
    ax.set_title("RQ1b: Quota Enforcement Under Hard Redis Outage (25-Req Burst)", fontsize=9.5)
    ax.set_ylim(0, 35)
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax.legend(loc="upper right", fontsize=7.5, ncol=2, frameon=True)

    plt.tight_layout()
    plt.savefig("paper_figures/fig2b_rq1_outage_burst.png", dpi=300)
    plt.close()

if __name__ == "__main__":
    draw_architecture()
    draw_outage_burst()
    print("Generated fig1_architecture.png and fig2b_rq1_outage_burst.png")
