import matplotlib.pyplot as plt
import matplotlib.patches as patches

plt.rcParams.update({"font.family": "serif", "figure.dpi": 300})

def draw_request_flow():
    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.05)
    ax.axis("off")

    def box(x, y, w, h, text, fc="#eef4fb", ec="#1f4e79", fs=7.0, bold=False):
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.08",
                                      facecolor=fc, edgecolor=ec, linewidth=1.1)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color="#111111")

    def arrow(x1, y1, x2, y2, label="", lx=None, ly=None, color="#333333", ls="-"):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="->", linestyle=ls, color=color, lw=1.0))
        if label:
            tx = (x1 + x2)/2 if lx is None else lx
            ty = (y1 + y2)/2 if ly is None else ly
            ax.text(tx, ty, label, ha="center", va="center", fontsize=6.5, color=color,
                    bbox=dict(boxstyle="round,pad=0.1", facecolor="white", edgecolor="none", alpha=0.85))

    # Row 1: Auth & Cache (N1 cache-first before pre-auth IP throttle)
    box(0.1, 4.5, 1.7, 0.85, "Incoming Request\n(X-API-Key)", fc="#fff4e5", ec="#d97706", fs=6.8, bold=True)
    box(2.1, 4.5, 1.9, 0.85, "Redis Metadata Cache\n(apikey:meta:<prefix>)\n[Cache-First Check]", fc="#eff6ff", ec="#1d4ed8", fs=6.8)
    box(4.35, 4.5, 2.0, 0.85, "PreAuthThrottle + PG\n[429 if IP exhausted]\nelse B-Tree / Lazy 12->20", fc="#ecfdf5", ec="#065f46", fs=6.5)
    box(6.7, 4.5, 3.0, 0.85, "SHA-256 + MessageDigest.isEqual()\n+ ScopeValidationFilter (read)\n[401 / 403 on fail]", fc="#eef4fb", ec="#1f4e79", fs=6.8)

    arrow(1.8, 4.92, 2.1, 4.92)
    arrow(4.0, 4.92, 4.35, 4.92, "Miss/\nErr", lx=4.17, ly=5.22)
    arrow(6.35, 4.92, 6.7, 4.92)
    # Cache hit shortcut arrow over top
    ax.annotate("", xy=(7.3, 5.38), xytext=(3.05, 5.38),
                arrowprops=dict(arrowstyle="->", connectionstyle="arc3,rad=-0.16", color="#1d4ed8", lw=1.0, ls="--"))
    ax.text(5.15, 5.82, "Cache Hit (60 s TTL)", ha="center", va="center", fontsize=6.5, color="#1d4ed8")

    # Row 2: RateLimitFilter
    box(3.35, 2.6, 3.3, 0.9, "RateLimitService.evaluate()\nBucket4j Redis CAS (bucket:tenant:<ownerId>)\n[500 ms timeout]", fc="#eff6ff", ec="#1d4ed8", bold=True)
    arrow(8.25, 4.5, 5.6, 3.5, "Auth OK", lx=7.15, ly=3.95)

    # Row 3: Healthy vs 3 Fallback branches
    box(0.2, 0.4, 2.05, 1.15, "Healthy Redis\n200 OK / 429\n(X-RateLimit-*)", fc="#ecfdf5", ec="#047857")
    box(2.65, 0.4, 2.1, 1.15, "FAIL_CLOSED\nReject Request\nHTTP 503", fc="#fef2f2", ec="#b91c1c")
    box(5.15, 0.4, 2.1, 1.15, "FAIL_OPEN\nBypass Quota\nHTTP 200 OK", fc="#fffbeb", ec="#d97706")
    box(7.65, 0.4, 2.15, 1.15, "LOCAL_FALLBACK\nCaffeine Bucket\nHTTP 200 / 429", fc="#f0fdf4", ec="#15803d")

    arrow(4.0, 2.6, 1.25, 1.55, "Redis OK", lx=2.35, ly=2.15, color="#047857")
    arrow(4.6, 2.6, 3.7, 1.55, "Fault", lx=3.95, ly=2.1, color="#b91c1c", ls="--")
    arrow(5.4, 2.6, 6.2, 1.55, "Fault", lx=5.95, ly=2.1, color="#d97706", ls="--")
    arrow(6.0, 2.6, 8.7, 1.55, "Fault", lx=7.6, ly=2.15, color="#15803d", ls="--")

    plt.tight_layout()
    plt.savefig("paper_figures/fig1b_request_flow.png", dpi=300)
    plt.close()
    print("Generated paper_figures/fig1b_request_flow.png")

if __name__ == "__main__":
    draw_request_flow()
