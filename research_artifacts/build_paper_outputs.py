import os
import pymupdf
from docx import Document
from docx.shared import Inches, Pt, Mm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Image,
    Table, TableStyle, FrameBreak, NextPageTemplate, KeepTogether
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

TITLE = "Empirical Evaluation of Rate-Limit Fallback Strategies and Constant-Time API-Key Digest Verification in Multi-Tenant API Gateways"

ABSTRACT = (
    "Shared multi-tenant API gateways must reconcile competing operational demands: isolating well-behaved tenants "
    "from the noisy-neighbor problem through per-tenant quota isolation, mitigating timing side channels during credential "
    "digest verification, and preserving rate-limiting guarantees when the centralized state store degrades. This paper "
    "presents the design, implementation, and empirical evaluation of a containerized Spring Boot 4.1.0 multi-tenant "
    "API gateway integrating 72-bit prefix-indexed SHA-256 key verification with constant-time digest comparison, "
    "cache-first authentication with bounded per-IP pre-authentication throttling (burst 15, 30 failures/min) that "
    "prevents valid cached tenants from being locked out behind shared NATs, Redis-backed metadata caching with "
    "best-effort revocation eviction, and distributed per-tenant Bucket4j token-bucket rate limiting "
    "(bucket:tenant:<ownerId>) enforcing one authoritative tier per tenant with three selectable fallback modes: "
    "fail-closed, fail-open, and local Caffeine in-memory fallback. Using Toxiproxy fault injection and k6 load "
    "generation (10 VUs, 30 s fault window, five independent runs per mode), we measure availability, tail latency, "
    "and quota leakage under 3000 ms Redis latency degradation and hard outages. Inside the [16, 44) s steady-state "
    "degradation window, fail-closed yields 0.00% availability across all five runs (n=90 pooled, 63 HTTP 503, 27 timeouts), "
    "whereas fail-open (89.46% mean, 6.53 s p50) and local Caffeine fallback (68.31% mean, 7.01 s p50) preserve partial "
    "continuity at multi-second degraded latency. Under single-node hard outages against a fresh 10-request burst quota, "
    "fail-closed rejects all 25 requests with HTTP 503, fail-open admits all 25 requests (150% over-quota leakage), and "
    "local Caffeine fallback enforces the 10-request single-instance burst cap locally (10 HTTP 200, 15 HTTP 429). "
    "Under multi-tenant noisy-neighbor flooding (three repeated runs), the gateway throttles 97.20% of an aggressive "
    "STARTER tenant's flood traffic while preserving 100% request acceptance (0% HTTP 429) and 28.02 ms mean p99 latency "
    "for a well-behaved PRO tenant, achieving a normalized Jain's Fairness Index of 0.8850 (0.9964 under normal load). "
    "Randomized batched JVM microbenchmarking shows no statistically detectable position-dependent timing difference "
    "for MessageDigest.isEqual() (Spearman rho = 0.0008, p = 0.9559 across N=4,500 samples; Cohen's d = 0.0180), and "
    "PostgreSQL scaling tests up to 1,000,000 deterministic 20-character keys show B-tree prefix lookups remain at "
    "0.097 ms median versus 56.350 ms for sequential scans."
)

KEYWORDS = "API Gateway, Multi-Tenant Systems, Noisy Neighbor Problem, Rate Limiting, Redis, Tenant Isolation, Distributed Systems, Timing Side-Channel"

ALGO_LINES = [
    "Algorithm 1: Gateway Auth & Fallback Evaluation",
    "Require: HTTP req with X-API-Key k, trusted client IP ip",
    "1: if k == null or |k| < 20:",
    "2:   if PreAuthThrottle.isThrottled(ip): return 429 (Retry-After)",
    "3:   PreAuthThrottle.recordFailure(ip); return 401",
    "4: c \u2190 ApiKeyService.verifyFromCacheOnly(k)",
    "5: if c.status == HIT_VALID: meta \u2190 c.apiKey",
    "6: elif c.status == HIT_INVALID:",
    "7:   if PreAuthThrottle.isThrottled(ip): return 429 (Retry-After)",
    "8:   PreAuthThrottle.recordFailure(ip); return 401",
    "9: else:",
    "10:  if PreAuthThrottle.isThrottled(ip): return 429 (Retry-After)",
    "11:  meta \u2190 ApiKeyService.verify(k) (PG + lazy k[0..11])",
    "12:  if meta == null: recordFailure(ip); return 401",
    "13: if '/v1/' in req.uri and 'read' not in meta.scopes: return 403",
    "14: tier \u2190 TierService.getTier(meta.tier)",
    "15: if not rateLimitEnabled: return 200",
    "16: try: p \u2190 RedisCAS('bucket:tenant:' + meta.ownerId, tier)",
    "17:   return 200 if p.consumed else 429",
    "18: catch RedisException:",
    "19:   if mode == FAIL_CLOSED: return 503",
    "20:   elif mode == FAIL_OPEN: return 200",
    "21:   else: return Caffeine('bucket:tenant:' + meta.ownerId, tier).take() ? 200 : 429",
]

SECTIONS = [
    ("I. INTRODUCTION", None, [
        "Consolidating multiple tenant workloads behind a unified Application Programming Interface (API) gateway centralizes cross-cutting policy enforcement, including caller authentication, scope authorization, and resource-consumption controls [6]. However, multi-tenant shared-instance architectures [1], [2] expose two coupled engineering challenges: (i) the noisy-neighbor problem, where an aggressive or compromised tenant floods shared backend and gateway resources, inflating latency and degrading availability for well-behaved tenants [2], and (ii) credential verification routines that either leak secret structure through timing side channels [3] or degrade linearly with key-store size.",
        "A single shared global rate limiter is insufficient for multi-tenant isolation because it cannot distinguish well-behaved callers from abusive tenants, allowing one tenant's traffic spike to exhaust another tenant's service-level entitlement. Enforcing independent per-tenant quotas resolves this interference, yet distributed gateway deployments introduce coordination challenges [4]: naive per-node counters allow global quota drift across instances, whereas centralized Redis-backed counters introduce network round-trip latency and a critical availability dependency. When Redis degrades or partitions, gateways must trade off strict quota integrity against request admission through explicit fallback strategies.",
        "Similarly, security guidelines recommend constant-time credential comparison to mitigate remote timing attacks [5], yet developers rarely verify whether Java's standard primitives avoid measurable timing signals under modern Just-In-Time (JIT) compilation, or quantify the end-to-end latency profile of prefix-indexed lookup and caching across orders of magnitude of provisioned keys.",
        "This paper makes five contributions: (1) a stateless Spring Boot 4.1.0 multi-tenant gateway combining SecureRandom key generation (192-bit raw key entropy) with a 20-character, 72-bit random prefix index (VARCHAR(20)) and lazy legacy-prefix compatibility, SHA-256 hashing with MessageDigest.isEqual(), cache-first verification with bounded per-IP invalid-key throttling (burst 15, 30 failures/min) that preserves valid cached tenants behind shared NATs, Redis metadata caching (60 s TTL) with PostgreSQL fallback and best-effort revocation eviction, authoritative per-tenant Bucket4j Compare-And-Swap (CAS) rate limiting (bucket:tenant:<ownerId>), and backpressure-bounded asynchronous logging; (2) implementation and Toxiproxy/k6 benchmarking of FAIL_CLOSED (HTTP 503), FAIL_OPEN, and Caffeine LOCAL_FALLBACK modes (10 VUs, 30 s fault window, five independent runs/mode, separating steady-state [16, 44) s from boundary-crossing requests) plus hard outages; (3) a randomized batched Java 21 timing evaluation of String.equals() versus MessageDigest.isEqual(); (4) PostgreSQL and Redis scaling measurements across 100, 10,000, and 1,000,000 deterministic 20-character API-key rows; and (5) multi-tenant noisy-neighbor isolation evaluation reporting per-tenant throughput, acceptance rate, p99 latency, normalized Jain's Fairness Index, and container CPU/memory footprint."
    ]),
    ("II. RELATED WORK", "rel", [
        "Brumley and Boneh [3] demonstrated that statistical analysis of subtle execution-time differences enables remote recovery of RSA private keys in OpenSSL over local networks, establishing timing side channels as a practical threat. The OWASP API Security Top 10 [6] identifies Broken Authentication (API2) and Unrestricted Resource Consumption (API4) as primary API risks. While the OWASP Authentication Cheat Sheet [5] focuses on password-hash verification and uniform authentication responses to limit side-channel and brute-force exposure, high-entropy API keys verified via SHA-256 digests apply the same constant-time comparison principle using Java 21's MessageDigest.isEqual() [7].",
        "In multi-tenant SaaS systems, Kwok et al. [1] introduced a shared-instance architecture for electronic contract management using tenant-scoped configuration and data partitioning, while Walraven et al. [2] demonstrated adaptive performance-isolation middleware to prevent noisy-neighbor degradation across competing tenants. Our work extends these principles to the API gateway layer by empirically evaluating how shared-store failures, noisy-neighbor floods, and authentication scale affect security and availability guarantees.",
        "For distributed rate limiting, Raghavan et al. [4] emulated a single shared token bucket across distributed cloud limiters using a gossip-based peer-to-peer protocol that exchanges demand estimates without a central store. In contrast, our gateway uses a centralized Redis [8] store with Bucket4j [9] Compare-And-Swap (CAS) atomic updates for strict global consistency while Redis is healthy, and falls back to local Caffeine buckets when Redis degrades. Classical rate-limiting algorithms exhibit distinct memory, burst, and coordination trade-offs (Table I): Fixed Window Counters require O(1) state but allow up to 2x boundary spikes; Sliding Window Logs eliminate boundary spikes at O(N) memory cost; Sliding Window Counters approximate rolling windows in O(1) space without burst accumulation; Leaky Bucket enforces a fixed drain rate; and Token Bucket accommodates controlled bursts up to capacity B while sustaining refill rate r in O(1) state. We selected Token Bucket because multi-tenant SLAs explicitly pair per-minute quotas with burst capacities, while instrumenting Toxiproxy [10] and k6 [11] to quantify fallback trade-offs under standardized HTTP 429 / Retry-After semantics [12]."
    ]),
    ("III. SYSTEM ARCHITECTURE AND DESIGN", "arch", [
        "As illustrated in Fig. 1, incoming requests traverse two ordered Spring Security filter chains: an administrative chain (/admin/**) protected by HTTP Basic authentication and an API chain enforcing stateless per-request validation.",
        "A. API-Key Lifecycle and Constant-Time Digest Verification: Keys are generated via SecureRandom (24 random bytes, 192 bits of entropy), URL-safe Base64-encoded into 32 characters, and prefixed with sk_live_ (8 characters), yielding a 40-character raw key. PostgreSQL 16 (api_keys) persists a 20-character prefix (key_prefix VARCHAR(20)) under a unique B-tree index (idx_apikeys_prefix) alongside the 64-character hexadecimal SHA-256 digest (key_hash). Because sk_live_ occupies 8 fixed characters, key_prefix retains 12 random Base64URL characters (72 bits of entropy), yielding a birthday-paradox collision probability of ~1.06e-10 at 10^6 keys. For backward compatibility with pre-existing 12-character prefix rows, ApiKeyService.verify() falls back to a 12-character lookup on a 20-character miss and, only after successful SHA-256 verification of a non-revoked key, atomically upgrades key_prefix to 20 characters in an isolated transaction. On each request, ApiKeyAuthFilter resolves the client IP via PreAuthThrottleService.resolveClientIp(), which uses request.getRemoteAddr() and ignores X-Forwarded-For unless trust-forwarded-for=true and the immediate peer belongs to trusted-proxies. After rejecting malformed (<20-character) keys, ApiKeyAuthFilter performs a cache-first check (verifyFromCacheOnly()): if the key hits Redis (apikey:meta:<prefix>, 60 s TTL) and passes revocation and MessageDigest.isEqual() [7] checks, the request proceeds immediately even if another client behind the same NAT exhausted the IP failure budget. On a cache miss (or Redis error), ApiKeyAuthFilter checks PreAuthThrottleService (Caffeine maximumSize=10,000, 5 min idle expiry, burst 15, refill 30 failures/min) before querying PostgreSQL, returning HTTP 429 with ceiling Retry-After (2 s at 30/min) without touching the database. Unthrottled misses query PostgreSQL, validate SHA-256 via MessageDigest.isEqual(), and repopulate Redis only on DB hits. Administrative revocation marks revoked = true in PostgreSQL and performs best-effort Redis eviction; if Redis is unreachable during revocation or a concurrent read repopulates the cache from a pre-revoke snapshot, a revoked entry can remain usable up to its 60 s TTL. ScopeValidationFilter verifies required scopes (e.g., read on /v1/**), returning HTTP 403 on mismatch.",
        "B. Distributed Rate Limiting, Mathematical Model, and Fallback: RateLimitFilter delegates quota checks to RateLimitService, which resolves each tenant's authoritative SLA tier from PostgreSQL (tenants joined with rate_limit_tiers, Table II)—rejecting mixed-tier key creation and invalidating both Redis and local buckets upon explicit tier changes—and enforces shared per-tenant buckets (bucket:tenant:<ownerId>) across all API keys belonging to the same tenant via Bucket4j's JedisBasedProxyManager using Compare-And-Swap (CAS) atomic updates. Strict global quota consistency holds only while Redis is healthy. The theoretical Token Bucket model tracks available tokens T(t) given bucket capacity B, refill rate r = RPM / 60 tokens/s, last update time t0, and request cost c = 1, as shown in (1). A request is admitted iff T(t) >= c, updating T(t) \u2190 T(t) - c. In the actual implementation, Bucket4j's refillGreedy strategy computes continuous nanosecond-precision token replenishment inside an atomic Redis CAS state transition rather than a discrete background timer. As shown in Fig. 2 and Algorithm 1, when Redis throws a connection or timeout exception, RateLimitService.evaluate() executes FAIL_CLOSED (HTTP 503 with Retry-After), FAIL_OPEN (allow all), or LOCAL_FALLBACK (instance-local Caffeine cache, maximumSize=100,000, 10 min idle expiry, HTTP 200/429; on first Redis failure per instance, local buckets initialize with full tier.getBurstCapacity() without deducting prior Redis consumption).",
        "C. Asynchronous Usage Logging and Rollup: Protected endpoints emit UsageEvent records to an @Async executor (core=4, max=8, queue=500) configured with CallerRunsPolicy backpressure to decouple PostgreSQL writes from request latency under normal load; however, if the 500-task queue saturates, CallerRunsPolicy executes the persistence task synchronously on the calling HTTP thread. A nightly ShedLock-coordinated job aggregates events into usage_daily_rollup and prunes raw rows older than 30 days."
    ]),
    ("IV. EXPERIMENTAL METHODOLOGY", "meth", [
        "All server experiments were executed on a single-host Windows 11 environment (Table III) against the frozen gateway build (commit edd2c66) with pre-authentication throttling configured at burst 15 and 30 failures/min (trust-forwarded-for=false).",
        "A. RQ1 (Redis Fault-Injection and Hard-Outage Protocol): The gateway container was routed to Redis through Toxiproxy with a 500 ms Jedis/Spring Redis client timeout. Availability is defined as Availability (%) = (N_200 / N_total) x 100, and latency percentiles (p50, p95, p99) include timed-out requests recorded at k6's 8000 ms timeout. Two fault scenarios were evaluated across all three fallback modes: (1) Latency Degradation (RQ1a), using an ENTERPRISE key (6,000 req/min, burst 1,000) across five independent 60 s k6 runs per mode (10 VUs, 0.25 s think time, 8000 ms timeout) comprising a 0-15 s baseline, a 15-45 s 3000 ms latency fault window, and a 45-60 s recovery window. Using a window-classification rule fixed prior to the five confirmatory runs (start = end - duration, informed by earlier exploratory boundary observations), we partition each run into five complete, non-overlapping classes: Baseline (end < 15 s), Cross-Start (start < 16 s and 15 <= end < 44 s), steady-state In-Fault (start >= 16 s and end < 44 s), Cross-Recovery (start < 45 s and end >= 44 s), and Recovery (start >= 45 s); and (2) Hard Outage Burst (RQ1b), issuing 25 sequential requests with a STARTER key (burst 10, 60 req/min) immediately after disabling redis_proxy (enabled=false).",
        "B. RQ2a (Timing-Safety Microbenchmark): To overcome Windows System.nanoTime() (~100 ns) quantization and JIT ordering bias, we warmed up String.equals() and MessageDigest.isEqual() for 100,000 iterations on 64-character SHA-256 hex digests, then collected 500 batched samples (1,000 ops/sample) in randomized position order across nine mismatch offsets {0, 8, 16, 24, 32, 40, 48, 56, 63} (N = 4,500 samples/method). Endpoint comparison between offset 0 (n0=500) and offset 63 (n63=500) used Welch's t-test and independent-samples Cohen's d = (mean63 - mean0) / s_pooled (computed directly from raw sample variances), while monotonic trend across all nine offsets (N=4,500) used Spearman rank correlation (rho).",
        "C. RQ2b (Key-Inventory Scalability): PostgreSQL was seeded to 100, 10,000, and 1,000,000 rows in api_keys using deterministic 20-character sequential benchmark prefixes (sk_live_ + 12 hex digits) followed by ANALYZE; this isolates B-tree indexing scalability on the 20-character prefix column without triggering legacy fallback, while random prefix collision resistance is governed analytically by the 72-bit production prefix. At each scale, we measured (i) 10 s k6 cache-hit latency (2 VUs, ENTERPRISE key), (ii) 30 sequential cache-miss HTTP requests after evicting the key's 20-character Redis metadata, and (iii) 10 repetitions of PostgreSQL EXPLAIN ANALYZE comparing B-tree index scan against sequential scan.",
        "D. RQ3 (Noisy-Neighbor Isolation, Fairness, and Resource Footprint): Using two independent keys (STARTER and PRO) over 35 s k6 runs (excluding the initial 5 s warm-up yielded 28.97-29.33 s of measured traffic), we evaluated: (A) Unthrottled Baseline via gateway.ratelimit.enabled=false; (B) Normal Traffic (STARTER 0.5 req/s, PRO 5 req/s); and (C/D) Three Repeated Noisy Runs where STARTER floods at 4 VUs (0.1 s think time, ~36 req/s) while PRO remains at 5 req/s. Fairness is quantified via Jain's Fairness Index [13], shown in (2), where x_i = min(1, RPM_accepted,i / RPM_SLA,i) normalizes accepted throughput against each tenant's SLA entitlement. Simultaneously, docker stats sampled container CPU% and memory (MiB) at 1 s intervals across idle (10 s), Scenarios A-C, and recovery (10 s)."
    ]),
    ("V. RESULTS AND DISCUSSION", "results", [
        "A. RQ1: Availability, Tail Latency, and Quota Leakage: Fig. 3 shows 1-second binned availability and p95 latency across the 60 s timeline (pooled across five runs/mode), while Table IV and Table V summarize RQ1a, per-run counts, and RQ1b. Under slow Redis degradation (3000 ms latency), steady-state In-Fault ([16, 44) s) p50 latency reaches 6.53-7.02 s and p95/p99 reach 8.00 s across all three modes. While per-span tracing was not attached to the k6 runs, this ~6.5-7.0 s inflation is consistent with a compounding hypothesis in which cache-first verifyFromCacheOnly() Redis lookups, ApiKeyService.verify() fallback/writes, JedisPool borrow checks (testOnBorrow=true), and Bucket4j CAS operations each encounter 500 ms client timeouts under 10 concurrent VUs, pushing 11-27 steady-state requests past k6's 8000 ms timeout. Inside steady-state In-Fault, fail-closed yields 0.00% availability across all five runs (n=90 pooled, 63 HTTP 503, 27 timeouts), whereas fail-open (89.46 +/- 11.08%, 94/105) and local fallback (68.31 +/- 8.65%, 61/88) preserve partial continuity at multi-second degraded latency. Under a hard Redis outage (Fig. 4), requests complete in 39.42-47.75 ms median latency across all three modes: fail-closed rejects all 25 burst requests (HTTP 503, 0% leakage), fail-open admits all 25 (150% leakage), and local Caffeine fallback enforces the 10-request single-instance burst limit (10 HTTP 200, 15 HTTP 429). All modes recover to 100% availability upon restoration.",
        "B. RQ2a: Timing-Attack Resistance: Fig. 5 and Table VI present the randomized batched JVM timing results. For String.equals(), median execution time rises non-monotonically from 4.000 ns at position 0 to 4.900 ns at position 63 (with minor dips at offsets 24 and 56; mean 5.016 ns to 6.356 ns; Welch's t = -2.9325, p = 0.0035; Cohen's d = 0.1855; Spearman rho = 0.3379, p = 1.34e-120 across N=4,500 samples). In contrast, MessageDigest.isEqual() exhibits a flat 66.200 ns median across all positions (p = 0.7758 between endpoints, Cohen's d = 0.0180, rho = 0.0008, p = 0.9559 across N=4,500 samples), showing no statistically detectable position-dependent timing difference under this microbenchmark (though a non-significant microbenchmark result does not prove absence of timing leakage elsewhere in the stack). Although constant-time comparison incurs a ~14x median overhead relative to String.equals() (66.2 ns vs. 4.7 ns), 66 ns is negligible relative to millisecond-scale network and DB I/O.",
        "C. RQ2b: Authentication Scalability: Fig. 6 and Table VII show gateway and database latency from 100 to 1,000,000 deterministic 20-character keys. End-to-end cache-hit p50 latency remains bounded (14.92 ms at 100, 18.01 ms at 10K, 10.81 ms at 1M as JIT/pools warm up), and cache-miss p50 stays between 26.52 ms and 34.32 ms. Ten-repetition PostgreSQL EXPLAIN ANALYZE measurements show sub-millisecond B-tree index lookup medians across all three scales (0.072 ms at 100 [mean 0.071 ms], 0.086 ms at 10K [mean 0.102 ms], and 0.097 ms at 1M [mean 0.166 ms]), whereas sequential scans degrade from 0.067 ms to 56.350 ms median (62.007 ms mean) at 1M rows (a 581x median penalty).",
        "D. RQ3: Noisy-Neighbor Isolation, Fairness, and Footprint: Table VIII and Figs. 7-9 summarize the multi-tenant isolation runs (verified by an independent pure-Python recalculation script). Under Scenario B (normal load), both tenants achieve 0% rejection and J = 0.9964. Across three repeated noisy runs (C1-C3), STARTER floods at 35.22-35.69 req/s, of which 97.19%-97.21% is rejected with HTTP 429, capping accepted throughput at 0.99 req/s (matching its 60 req/min entitlement). Meanwhile, PRO maintains 100% request acceptance (4.64-4.70 req/s, 0% HTTP 429) with mean p99 latency of 28.02 ms (42.47 ms in unthrottled Scenario A, a -34.02% difference consistent with progressive JVM JIT and connection-pool warm-up across consecutive runs; in Scenario B, cold-start tail latency reached 79.35 ms). Normalized Jain's fairness averages 0.8850 during noisy runs because STARTER saturates 100% of its quota while PRO intentionally offers ~47% of its 600 req/min entitlement, reflecting unequal demand relative to quota rather than unfairness. Container telemetry (Table IX, Fig. 10) shows api-gateway-app CPU rises from 1.23% idle to 50.25%-73.49% avg (144.26%-361.98% peak) under noisy flooding while memory remains bounded at 313.90-355.20 MiB, returning to 0.51% CPU during recovery. Across C1-C3, api-gateway-redis stays at 4.37%-5.48% avg CPU and at most 10.80 MiB peak memory, returning to 3.82% CPU during recovery."
    ]),
    ("VI. THREATS TO VALIDITY AND LIMITATIONS", None, [
        "1) Prefix Entropy and Benchmark Scope: The 20-character key_prefix retains 72 random bits (~1.06e-10 collision probability at 10^6 random keys); however, RQ2b's 1M-row database scaling test used 20-character deterministic sequential prefixes and therefore validates B-tree scaling rather than random-prefix collision resistance.",
        "2) Consistency, Revocation, and Backpressure Trade-Offs: Strict global quota consistency holds only while Redis is healthy. LOCAL_FALLBACK initializes fresh per-instance Caffeine buckets (maximumSize=100,000, 10 min idle expiry) without deducting prior Redis consumption, permitting temporary per-instance burst amplification across N-instance clusters or when a quota was partially consumed prior to Redis failure; multi-instance convergence and partially consumed fallback were not benchmarked in RQ1b. Likewise, if Redis fails during revoke() or a concurrent read repopulates the cache from a pre-revoke snapshot, a revoked key can remain usable up to its 60 s TTL; and if the 500-task logging queue saturates, CallerRunsPolicy runs persistence synchronously on the HTTP thread.",
        "3) Timeout Amplification Hypothesis: Compounding 500 ms Redis timeouts across cache-first verification, DB fallback cache writes, and Bucket4j CAS is hypothesized to dominate fault-window latency (per-span tracing was not collected); adding a resilience circuit breaker could fail fast without waiting on multiple sequential timeouts.",
        "4) Timing-Security Scope: Constant-time digest comparison (MessageDigest.isEqual()) does not make the entire request path timing-invariant; cache hits vs. database misses and unknown-prefix lookups remain distinguishable in latency, and bounded per-IP pre-auth throttling only bounds statistical sampling rate from a single source IP without preventing distributed multi-IP probing. Single-host Docker workloads also reflect synthetic steady/burst traffic rather than multi-region WAN traces."
    ]),
    ("VII. CONCLUSION AND FUTURE WORK", None, [
        "We presented and empirically evaluated a multi-tenant Spring Boot 4.1.0 API gateway combining 72-bit prefix-indexed SHA-256 constant-time digest verification, cache-first authentication with bounded per-IP pre-authentication throttling, Redis metadata caching, and authoritative per-tenant Bucket4j rate limiting with configurable fallback modes. Inside [16, 44) s 3000 ms Redis degradation across five independent runs per mode (10 VUs), fail-closed yields 0.00% availability while fail-open (89.46% mean, 6.53 s p50) and local Caffeine fallback (68.31% mean, 7.01 s p50) preserve partial continuity at multi-second degraded latency rather than normal-path performance; under single-node hard outages against a fresh 10-request burst, local fallback enforces the 10-request single-instance cap locally. Multi-tenant noisy-neighbor testing confirms 100% PRO request acceptance (0% HTTP 429) while throttling 97.20% of aggressive STARTER flood traffic. Future work includes circuit-breaker integration and multi-instance (N in {2, 4}) convergence testing."
    ]),
]

TABLES = {
    "tab_algos": (
        "TABLE I. CLASSICAL RATE-LIMITING ALGORITHMS (AUTHOR SYNTHESIS)",
        [
            ["Algorithm", "Mem", "Bursts", "Boundary", "Dist. Sync", "Tenant Fit"],
            ["Fixed Window", "O(1)", "Poor", "2x spike", "Atomic INCR", "Moderate"],
            ["Sliding Log", "O(N)", "Exact", "None", "Sorted Set", "High RAM"],
            ["Sliding Cnt.", "O(1)", "None", "Smoothed", "Dual-key", "No bursts"],
            ["Leaky Bucket", "O(1)", "Fixed", "None", "CAS / Lua", "Strict"],
            ["Token Bucket", "O(1)", "Config.", "None", "CAS / Lua", "Tiered SLA"],
        ]
    ),
    "tab_sla": (
        "TABLE II. CONFIGURED TENANT SLA TIERS (V2__create_rate_limit_tiers.sql)",
        [
            ["Tenant Tier", "Requests / Min", "Burst (B)", "Enforced Scope"],
            ["STARTER", "60", "10", "read on /v1/**"],
            ["PRO", "600", "100", "read on /v1/**"],
            ["ENTERPRISE", "6,000", "1,000", "read on /v1/**"],
        ]
    ),
    "tab_env": (
        "TABLE III. EXPERIMENTAL TESTBED ENVIRONMENT SPECIFICATIONS",
        [
            ["Component", "Verified Specification / Parameters"],
            ["Processor & RAM", "12th Gen Intel Core i5-1235U (10C/12T), 15.69 GB RAM"],
            ["OS & Container", "Windows 11 Home (Build 26300), WSL2, Docker Engine 29.7.2"],
            ["Gateway Stack", "Java 21.0.8, Spring Boot 4.1.0, Bucket4j 8.19.0, Caffeine 3.2.4"],
            ["State & Storage", "Redis 7-alpine (Jedis), PostgreSQL 16-alpine (Flyway)"],
            ["Fault & Load", "Toxiproxy 2.9.0, k6 v2.2.0"],
            ["RQ3 Workloads", "35 s (5 s warmup excl.); ST 4 VUs/0.1s, PRO 1 VU/0.2s"],
        ]
    ),
    "tab1": (
        "TABLE IV. RQ1 SUMMARY: 10-VU LATENCY DEGRADATION (5 RUNS/MODE) AND HARD-OUTAGE BURST",
        [
            ["Metric", "Fail-Closed", "Fail-Open", "Local Fallback"],
            ["Baseline Avail. (%)", "100.0 (n=2815)", "100.0 (n=2806)", "100.0 (n=2797)"],
            ["Steady Fault [16,44)s", "0.00 (n=90)", "89.52 (n=105)", "69.32 (n=88)"],
            ["Per-Run Mean +/- SD", "0.00 +/- 0.00%", "89.46 +/- 11.08%", "68.31 +/- 8.65%"],
            ["Steady 200/503/TO", "0 / 63 / 27", "94 / 0 / 11", "61 / 0 / 27"],
            ["Cross-Start 200/503/TO", "0 / 25 / 25", "17 / 0 / 33", "21 / 0 / 29"],
            ["Cross-Recov. 200/503", "23 / 6", "34 / 0", "44 / 0"],
            ["Recovery Avail. (%)", "100.0 (n=2814)", "100.0 (n=2809)", "100.0 (n=2808)"],
            ["Base p50 / p95 (ms)", "13.70 / 32.76", "13.73 / 32.23", "14.83 / 36.58"],
            ["Steady p50/p95/p99", "7021/8001/8002", "6534/8001/8002", "7012/8000/8002"],
            ["Hard Outage 200/429/503", "0 / 0 / 25", "25 / 0 / 0", "10 / 15 / 0"],
            ["Outage Median Lat. (ms)", "39.42", "47.75", "40.82"],
        ]
    ),
    "tab1_runs": (
        "TABLE V. RQ1a PER-RUN REQUEST CLASS COUNTS (B=BASE, CS=CROSS-START, IF=IN-FAULT, CR=CROSS-RECOV, R=RECOVERY)",
        [
            ["Run", "B", "CS", "IF (200/503/TO)", "CR", "R", "Total"],
            ["FC R1", "544", "10", "20 (0/15/5)", "5", "561", "1140"],
            ["FC R2", "562", "10", "16 (0/10/6)", "6", "562", "1156"],
            ["FC R3", "570", "10", "16 (0/10/6)", "6", "563", "1165"],
            ["FC R4", "569", "10", "20 (0/15/5)", "5", "564", "1168"],
            ["FC R5", "570", "10", "18 (0/13/5)", "7", "564", "1169"],
            ["FO R1", "550", "10", "22 (18/0/4)", "6", "561", "1149"],
            ["FO R2", "563", "10", "20 (15/0/5)", "6", "561", "1160"],
            ["FO R3", "564", "10", "24 (24/0/0)", "8", "563", "1169"],
            ["FO R4", "570", "10", "18 (18/0/0)", "6", "561", "1165"],
            ["FO R5", "559", "10", "21 (19/0/2)", "8", "563", "1161"],
            ["LF R1", "516", "10", "22 (18/0/4)", "19", "561", "1128"],
            ["LF R2", "570", "10", "18 (13/0/5)", "7", "560", "1165"],
            ["LF R3", "570", "10", "16 (10/0/6)", "6", "564", "1166"],
            ["LF R4", "570", "10", "16 (10/0/6)", "6", "562", "1164"],
            ["LF R5", "571", "10", "16 (10/0/6)", "6", "561", "1164"],
        ]
    ),
    "tab2": (
        "TABLE VI. RQ2a STATISTICAL COMPARISON (500 BATCHED SAMPLES/POS)",
        [
            ["Metric", "String.equals()", "MessageDigest.isEqual()"],
            ["Overall Mean / Med (ns)", "5.685 / 4.700", "77.300 / 66.200"],
            ["Pos 0 -> 63 Med (ns)", "4.000 -> 4.900", "66.200 -> 66.200"],
            ["Welch's t (0 vs 63)", "-2.9325 (p=0.0035)", "-0.2848 (p=0.7758)"],
            ["Cohen's d (0 vs 63)", "0.1855", "0.0180"],
            ["Spearman rho (N=4500)", "0.3379 (p<1e-119)", "0.0008 (p=0.9559)"],
        ]
    ),
    "tab3": (
        "TABLE VII. RQ2b LATENCY SCALING ACROSS 100 TO 1,000,000 API KEYS",
        [
            ["Measurement Layer", "100", "10K", "1M"],
            ["Cache Hit p50/p95 (ms)", "14.92 / 29.66", "18.01 / 29.13", "10.81 / 19.09"],
            ["DB Miss p50/p95 (ms)", "31.82 / 45.64", "34.32 / 57.49", "26.52 / 43.45"],
            ["PG Index / Seq Med (ms)", "0.072 / 0.067", "0.086 / 1.623", "0.097 / 56.350"],
        ]
    ),
    "tab_nn": (
        "TABLE VIII. RQ3 MULTI-TENANT NOISY-NEIGHBOR ISOLATION RESULTS",
        [
            ["Scenario", "ST Off/Acc", "ST 429%", "PRO Acc", "PRO p99", "Jain J"],
            ["A: Baseline", "0.51 / 0.51", "0.0%", "4.64", "42.47 ms", "0.9976"],
            ["B: Normal", "0.51 / 0.51", "0.0%", "4.53", "79.35 ms", "0.9964"],
            ["C1: Noisy R1", "35.22 / 0.99", "97.19%", "4.64", "34.40 ms", "0.8844"],
            ["C2: Noisy R2", "35.62 / 0.99", "97.21%", "4.65", "27.10 ms", "0.8844"],
            ["C3: Noisy R3", "35.69 / 0.99", "97.21%", "4.70", "22.57 ms", "0.8862"],
            ["Noisy Mean", "35.51 / 0.99", "97.20%", "4.66", "28.02 ms", "0.8850"],
        ]
    ),
    "tab_res": (
        "TABLE IX. CONTAINER RESOURCE FOOTPRINT (DOCKER STATS, 1s)",
        [
            ["Stage", "App CPU Avg/Pk", "App Mem", "Redis CPU", "Redis Mem Avg/Pk"],
            ["Idle (10s)", "1.23 / 3.34%", "313.90 MiB", "1.00%", "10.67 / 10.79 MiB"],
            ["Baseline (A)", "20.80 / 96.91%", "326.25 MiB", "3.25%", "11.02 / 14.98 MiB"],
            ["Normal (B)", "23.01 / 48.96%", "344.26 MiB", "3.51%", "10.65 / 11.01 MiB"],
            ["Noisy (C1-C3)", "50.3-73.5 / 362%", "336.0-355.2", "4.37-5.48%", "10.6-10.6 / 10.8 MiB"],
            ["Recovery", "0.51 / 0.58%", "340.07 MiB", "3.82%", "10.74 / 10.79 MiB"],
        ]
    ),
}

REFS = [
    "[1] T. Kwok, T. Nguyen, and L. Lam, \"A software as a service with multi-tenancy support for an electronic contract management application,\" in Proc. IEEE Int. Conf. Services Computing (SCC), vol. 2, 2008, pp. 179-186, doi: 10.1109/SCC.2008.138.",
    "[2] S. Walraven, W. De Borger, B. Vanbrabant, B. Lagaisse, D. Van Landuyt, and W. Joosen, \"Adaptive performance isolation middleware for multi-tenant SaaS,\" in Proc. 8th IEEE/ACM Int. Conf. Utility and Cloud Computing (UCC), 2015, pp. 112-121, doi: 10.1109/UCC.2015.27.",
    "[3] D. Brumley and D. Boneh, \"Remote timing attacks are practical,\" Comput. Netw., vol. 48, no. 5, pp. 701-716, Aug. 2005, doi: 10.1016/j.comnet.2005.01.010.",
    "[4] B. Raghavan, K. Vishwanath, S. Ramabhadran, K. Yocum, and A. C. Snoeren, \"Cloud control with distributed rate limiting,\" in Proc. ACM SIGCOMM, 2007, pp. 337-348, doi: 10.1145/1282380.1282419.",
    "[5] OWASP Foundation, \"Authentication Cheat Sheet,\" OWASP Cheat Sheet Series. [Online]. Available: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html (Accessed Dec. 12, 2026).",
    "[6] OWASP Foundation, \"OWASP API Security Top 10 - 2023,\" 2023. [Online]. Available: https://owasp.org/API-Security/editions/2023/en/0x00-header/ (Accessed Dec. 12, 2026).",
    "[7] Oracle Corporation, \"MessageDigest (Java SE 21 Platform),\" 2023. [Online]. Available: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html (Accessed Dec. 12, 2026).",
    "[8] Redis Ltd., \"Redis Documentation,\" v7. [Online]. Available: https://redis.io/docs/latest/ (Accessed Dec. 12, 2026).",
    "[9] Bucket4j Project, \"Bucket4j Documentation,\" v8.19.0. [Online]. Available: https://bucket4j.com/ (Accessed Dec. 12, 2026).",
    "[10] Shopify, \"Toxiproxy,\" v2.9.0. [Online]. Available: https://github.com/Shopify/toxiproxy (Accessed Dec. 12, 2026).",
    "[11] Grafana Labs, \"k6 Load Testing Documentation,\" v2.2.0. [Online]. Available: https://grafana.com/docs/k6/latest/ (Accessed Dec. 12, 2026).",
    "[12] M. Nottingham and R. Fielding, \"Additional HTTP Status Codes,\" IETF RFC 6585, Apr. 2012.",
    "[13] R. Jain, D.-M. Chiu, and W. R. Hawe, \"A quantitative measure of fairness and discrimination for resource allocation in shared computer systems,\" Digital Equipment Corp., Tech. Rep. DEC-TR-301, Sep. 1984.",
]

FIGURES = {
    "fig1": ("paper_figures/fig1_architecture.png", "Fig. 1. Multi-tenant Spring Boot 4.1.0 API gateway architecture, filter chain, and Redis fallback paths."),
    "fig1b": ("paper_figures/fig1b_request_flow.png", "Fig. 2. Request processing flow showing Redis cache-miss fallback and rate-limit fault branches."),
    "fig2": ("paper_figures/fig2_rq1_availability.png", "Fig. 3. RQ1a: Gateway availability and p95 latency across fallback modes (10 VUs, 30 s fault window at 3000 ms Redis latency, five runs/mode)."),
    "fig3": ("paper_figures/fig2b_rq1_outage_burst.png", "Fig. 4. RQ1b: Quota enforcement across 25 burst requests (quota = 10) under hard Redis outage."),
    "fig4": ("paper_figures/fig3_rq2a_timing.png", "Fig. 5. RQ2a: Median and IQR execution time across mismatch positions for String.equals() vs. MessageDigest.isEqual()."),
    "fig5": ("paper_figures/fig4_rq2b_scale.png", "Fig. 6. RQ2b: (a) End-to-end gateway p50 latency and (b) PostgreSQL lookup time (log scale) from 100 to 1,000,000 keys."),
    "fig6": ("paper_figures/fig5_nn_throughput.png", "Fig. 7. Per-tenant offered vs. accepted throughput under baseline, normal, and noisy-neighbor traffic."),
    "fig7": ("paper_figures/fig6_nn_latency.png", "Fig. 8. Well-behaved PRO tenant tail latency (p50, p95, p99) across scenarios."),
    "fig8": ("paper_figures/fig7_jain_fairness.png", "Fig. 9. Normalized SLA Jain's Fairness Index across normal and three repeated noisy runs."),
    "fig9": ("paper_figures/fig8_resource_footprint.png", "Fig. 10. Gateway and Redis container (a) CPU and (b) memory footprint across lifecycle stages."),
}

def omml_run(text, italic=True):
    sty = "" if italic else '<m:rPr><m:sty m:val="p"/></m:rPr>'
    return f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="20"/></w:rPr><m:t>{text}</m:t></m:r>'

def build_eq1_omml():
    return parse_xml(f'''
    <m:oMathPara xmlns:m="{M_NS}" xmlns:w="{W_NS}">
      <m:oMath>
        {omml_run("T")}{omml_run("(", False)}{omml_run("t")}{omml_run(") = min(", False)}
        {omml_run("B")}{omml_run(", ", False)}{omml_run("T")}{omml_run("(", False)}
        <m:sSub><m:e>{omml_run("t")}</m:e><m:sub>{omml_run("0", False)}</m:sub></m:sSub>
        {omml_run(") + ", False)}{omml_run("r")}{omml_run(" \u00b7 (", False)}
        {omml_run("t")}{omml_run(" \u2212 ", False)}
        <m:sSub><m:e>{omml_run("t")}</m:e><m:sub>{omml_run("0", False)}</m:sub></m:sSub>
        {omml_run("))", False)}
      </m:oMath>
    </m:oMathPara>
    ''')

def build_eq2_omml():
    return parse_xml(f'''
    <m:oMathPara xmlns:m="{M_NS}" xmlns:w="{W_NS}">
      <m:oMath>
        {omml_run("J")}{omml_run("(", False)}
        <m:sSub><m:e>{omml_run("x")}</m:e><m:sub>{omml_run("1", False)}</m:sub></m:sSub>
        {omml_run(", ", False)}
        <m:sSub><m:e>{omml_run("x")}</m:e><m:sub>{omml_run("2", False)}</m:sub></m:sSub>
        {omml_run(", \u2026, ", False)}
        <m:sSub><m:e>{omml_run("x")}</m:e><m:sub>{omml_run("n")}</m:sub></m:sSub>
        {omml_run(") = ", False)}
        <m:f>
          <m:num>
            <m:sSup>
              <m:e>
                {omml_run("(", False)}
                <m:nary>
                  <m:naryPr><m:chr m:val="\u2211"/></m:naryPr>
                  <m:sub>{omml_run("i")}{omml_run("=1", False)}</m:sub>
                  <m:sup>{omml_run("n")}</m:sup>
                  <m:e><m:sSub><m:e>{omml_run("x")}</m:e><m:sub>{omml_run("i")}</m:sub></m:sSub></m:e>
                </m:nary>
                {omml_run(")", False)}
              </m:e>
              <m:sup>{omml_run("2", False)}</m:sup>
            </m:sSup>
          </m:num>
          <m:den>
            {omml_run("n")}
            <m:nary>
              <m:naryPr><m:chr m:val="\u2211"/></m:naryPr>
              <m:sub>{omml_run("i")}{omml_run("=1", False)}</m:sub>
              <m:sup>{omml_run("n")}</m:sup>
              <m:e>
                <m:sSubSup>
                  <m:e>{omml_run("x")}</m:e>
                  <m:sub>{omml_run("i")}</m:sub>
                  <m:sup>{omml_run("2", False)}</m:sup>
                </m:sSubSup>
              </m:e>
            </m:nary>
          </m:den>
        </m:f>
      </m:oMath>
    </m:oMathPara>
    ''')

def set_two_columns(section):
    sectPr = section._sectPr
    cols = sectPr.xpath("./w:cols")
    cols = cols[0] if cols else OxmlElement("w:cols")
    if not sectPr.xpath("./w:cols"):
        sectPr.append(cols)
    cols.set(qn("w:num"), "2")
    cols.set(qn("w:space"), "360")

def build_docx(filename="IEEE_Conference_Paper_Final.docx"):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Mm(210); sec.page_height = Mm(297)
    sec.top_margin = Mm(19); sec.bottom_margin = Mm(25.4)
    sec.left_margin = Mm(15); sec.right_margin = Mm(15)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"; normal.font.size = Pt(10)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(8)
    r = p_title.add_run(TITLE); r.font.name = "Times New Roman"; r.font.size = Pt(22); r.bold = True

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_auth.paragraph_format.space_after = Pt(10)
    r_a = p_auth.add_run("1st Given Name Surname\nDept. of Information Technology, Organization, City, Country\nemail@institution.edu")
    r_a.font.name = "Times New Roman"; r_a.font.size = Pt(10); r_a.italic = True

    sec2 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_two_columns(sec2)

    def add_para(text, bold_prefix=None, italic_prefix=False, space_after=4):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(space_after); p.paragraph_format.line_spacing = 1.05
        if bold_prefix:
            rb = p.add_run(bold_prefix); rb.bold = True; rb.italic = italic_prefix
            rb.font.name = "Times New Roman"; rb.font.size = Pt(9.5 if italic_prefix else 10)
        rt = p.add_run(text); rt.font.name = "Times New Roman"; rt.font.size = Pt(9.5 if italic_prefix else 10)

    add_para(ABSTRACT, bold_prefix="Abstract—", italic_prefix=True, space_after=4)
    add_para(KEYWORDS, bold_prefix="Keywords—", italic_prefix=True, space_after=8)

    def add_fig(key):
        path, cap = FIGURES[key]
        p_img = doc.add_paragraph(); p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(3); p_img.paragraph_format.space_after = Pt(2)
        p_img.add_run().add_picture(path, width=Inches(3.2))
        p_cap = doc.add_paragraph(); p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(5)
        rc = p_cap.add_run(cap); rc.font.name = "Times New Roman"; rc.font.size = Pt(8)

    def add_tab(key):
        cap, rows = TABLES[key]
        p_cap = doc.add_paragraph(); p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(4); p_cap.paragraph_format.space_after = Pt(2)
        rc = p_cap.add_run(cap); rc.font.name = "Times New Roman"; rc.font.size = Pt(8); rc.bold = True
        tbl = doc.add_table(rows=len(rows), cols=len(rows[0])); tbl.style = "Table Grid"
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = tbl.cell(i, j); cell.text = ""
                p = cell.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(val); r.font.name = "Times New Roman"; r.font.size = Pt(7.5)
                if i == 0: r.bold = True
        doc.add_paragraph().paragraph_format.space_after = Pt(3)

    def add_omml_eq(omml_elem, num_str):
        tbl = doc.add_table(rows=1, cols=2)
        borders = parse_xml(f'<w:tblBorders {nsdecls("w")}><w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/><w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/></w:tblBorders>')
        tbl._tbl.tblPr.append(borders)
        tbl.autofit = False
        tbl.columns[0].width = Inches(2.9); tbl.columns[1].width = Inches(0.5)
        p0 = tbl.cell(0, 0).paragraphs[0]; p0.alignment = WD_ALIGN_PARAGRAPH.CENTER; p0._p.append(omml_elem)
        p1 = tbl.cell(0, 1).paragraphs[0]; p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r1 = p1.add_run(num_str); r1.font.name = "Times New Roman"; r1.font.size = Pt(10)

    def add_algo():
        for idx, line in enumerate(ALGO_LINES):
            p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(1)
            r = p.add_run(line); r.font.name = "Courier New"; r.font.size = Pt(7.5)
            if idx == 0: r.bold = True

    for heading, tag, paras in SECTIONS:
        ph = doc.add_paragraph(); ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ph.paragraph_format.space_before = Pt(6); ph.paragraph_format.space_after = Pt(3)
        rh = ph.add_run(heading); rh.font.name = "Times New Roman"; rh.font.size = Pt(10); rh.bold = True
        for idx, para in enumerate(paras):
            add_para(para)
            if tag == "rel" and idx == 2: add_tab("tab_algos")
            if tag == "arch" and idx == 0: add_fig("fig1")
            if tag == "arch" and idx == 2:
                add_omml_eq(build_eq1_omml(), "(1)")
                add_tab("tab_sla"); add_fig("fig1b"); add_algo()
            if tag == "meth" and idx == 0: add_tab("tab_env")
            if tag == "meth" and idx == 4: add_omml_eq(build_eq2_omml(), "(2)")
            if tag == "results" and idx == 0: add_fig("fig2"); add_tab("tab1"); add_tab("tab1_runs"); add_fig("fig3")
            if tag == "results" and idx == 1: add_fig("fig4"); add_tab("tab2")
            if tag == "results" and idx == 2: add_fig("fig5"); add_tab("tab3")
            if tag == "results" and idx == 3:
                add_tab("tab_nn"); add_fig("fig6"); add_fig("fig7"); add_fig("fig8"); add_tab("tab_res"); add_fig("fig9")

    ph_ref = doc.add_paragraph(); ph_ref.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ph_ref.paragraph_format.space_before = Pt(6); ph_ref.paragraph_format.space_after = Pt(3)
    rr = ph_ref.add_run("REFERENCES"); rr.font.name = "Times New Roman"; rr.font.size = Pt(10); rr.bold = True
    for ref in REFS:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY; p.paragraph_format.space_after = Pt(2)
        r = p.add_run(ref); r.font.name = "Times New Roman"; r.font.size = Pt(8)
    doc.save(filename)
    print(f"Saved {filename}")

def build_pdf(fig_scale=1.15):
    w, h = A4
    margin_lr = 14.3 * mm
    margin_top = 19.0 * mm
    margin_bot = 25.4 * mm
    col_gap = 4.2 * mm
    col_w = (w - 2 * margin_lr - col_gap) / 2.0

    title_h = 46 * mm
    body1_h = h - margin_top - margin_bot - title_h
    p1_frames = [
        Frame(margin_lr, h - margin_top - title_h, w - 2 * margin_lr, title_h, id="title", topPadding=0, bottomPadding=2),
        Frame(margin_lr, margin_bot, col_w, body1_h, id="p1_left", topPadding=0, bottomPadding=0),
        Frame(margin_lr + col_w + col_gap, margin_bot, col_w, body1_h, id="p1_right", topPadding=0, bottomPadding=0),
    ]
    body_h = h - margin_top - margin_bot
    p2_frames = [
        Frame(margin_lr, margin_bot, col_w, body_h, id="p2_left", topPadding=0, bottomPadding=0),
        Frame(margin_lr + col_w + col_gap, margin_bot, col_w, body_h, id="p2_right", topPadding=0, bottomPadding=0),
    ]

    doc = BaseDocTemplate("IEEE_Conference_Paper.pdf", pagesize=A4)
    doc.addPageTemplates([
        PageTemplate(id="FirstPage", frames=p1_frames),
        PageTemplate(id="LaterPages", frames=p2_frames),
    ])

    st_title = ParagraphStyle("T", fontName="Times-Bold", fontSize=22, leading=25, alignment=TA_CENTER, spaceAfter=6)
    st_auth = ParagraphStyle("A", fontName="Times-Italic", fontSize=10, leading=12, alignment=TA_CENTER, spaceAfter=4)
    st_abs = ParagraphStyle("Abs", fontName="Times-Roman", fontSize=9, leading=10.8, alignment=TA_JUSTIFY, spaceAfter=4)
    st_head = ParagraphStyle("H1", fontName="Times-Bold", fontSize=10, leading=12, alignment=TA_CENTER, spaceBefore=8, spaceAfter=4)
    st_body = ParagraphStyle("B", fontName="Times-Roman", fontSize=10, leading=12.0, alignment=TA_JUSTIFY, spaceAfter=4.5)
    st_cap = ParagraphStyle("C", fontName="Times-Roman", fontSize=8, leading=9.5, alignment=TA_CENTER, spaceAfter=5)
    st_tcap = ParagraphStyle("TC", fontName="Times-Bold", fontSize=8, leading=9.5, alignment=TA_CENTER, spaceBefore=4, spaceAfter=2)
    st_algo = ParagraphStyle("Alg", fontName="Courier", fontSize=7.0, leading=8.4, alignment=TA_LEFT, spaceAfter=0.5)
    st_ref = ParagraphStyle("R", fontName="Times-Roman", fontSize=8, leading=9.4, alignment=TA_JUSTIFY, spaceAfter=2)

    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    story = [
        Paragraph(esc(TITLE), st_title),
        Paragraph("1st Given Name Surname &nbsp;&nbsp;&nbsp;&nbsp; 2nd Given Name Surname<br/>Dept. of Information Technology, Organization, City, Country &mdash; email@institution.edu", st_auth),
        NextPageTemplate("LaterPages"),
        FrameBreak(),
        Paragraph(f"<b><i>Abstract&mdash;</i></b>{esc(ABSTRACT)}", st_abs),
        Paragraph(f"<b><i>Keywords&mdash;</i></b>{esc(KEYWORDS)}", st_abs),
    ]

    def pdf_fig(key, img_h_mm):
        path, cap = FIGURES[key]
        story.append(KeepTogether([
            Spacer(1, 3),
            Image(path, width=col_w - 2 * mm, height=(img_h_mm * fig_scale) * mm, kind="proportional"),
            Paragraph(cap, st_cap)
        ]))

    def pdf_tab(key, first_col_ratio=0.38):
        cap, rows = TABLES[key]
        if key == "tab1_runs":
            cw = [col_w * r for r in (0.14, 0.11, 0.08, 0.30, 0.09, 0.12, 0.16)]
            fs = 6.5
        elif key == "tab_algos":
            cw = [col_w * r for r in (0.22, 0.11, 0.14, 0.16, 0.18, 0.19)]
            fs = 6.4
        else:
            cw = [col_w * first_col_ratio] + [(col_w * (1.0 - first_col_ratio)) / (len(rows[0]) - 1)] * (len(rows[0]) - 1)
            fs = 7.0
        t = Table(rows, colWidths=cw)
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
            ("FONTSIZE", (0, 0), (-1, -1), fs),
            ("ALIGN", (0, 0), (0, -1), "LEFT"),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("LINEABOVE", (0, 0), (-1, 0), 0.7, colors.black),
            ("LINEBELOW", (0, 0), (-1, 0), 0.4, colors.black),
            ("LINEBELOW", (0, -1), (-1, -1), 0.7, colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 1.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(KeepTogether([Paragraph(cap, st_tcap), t, Spacer(1, 3)]))

    def pdf_algo():
        algo_items = [Spacer(1, 2)]
        for idx, line in enumerate(ALGO_LINES):
            style = ParagraphStyle("AlgB", parent=st_algo, fontName="Courier-Bold") if idx == 0 else st_algo
            algo_items.append(Paragraph(esc(line).replace(" ", "&nbsp;"), style))
        algo_items.append(Spacer(1, 3))
        story.append(KeepTogether(algo_items))

    def pdf_eq(expr, num):
        eq_style = ParagraphStyle("Eq", fontName="Times-Italic", fontSize=9.5, leading=11, alignment=TA_CENTER)
        num_style = ParagraphStyle("EqN", fontName="Times-Roman", fontSize=9.5, leading=11, alignment=TA_RIGHT)
        t = Table([[Paragraph(expr, eq_style), Paragraph(f"({num})", num_style)]], colWidths=[col_w * 0.86, col_w * 0.14])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        story.append(KeepTogether([t, Spacer(1, 2)]))

    for heading, tag, paras in SECTIONS:
        story.append(Paragraph(heading, st_head))
        for idx, para in enumerate(paras):
            story.append(Paragraph(esc(para), st_body))
            if tag == "rel" and idx == 2: pdf_tab("tab_algos", 0.24)
            if tag == "arch" and idx == 0: pdf_fig("fig1", 32)
            if tag == "arch" and idx == 2:
                pdf_eq("T(t) = min(B, T(t<sub>0</sub>) + r &middot; (t &minus; t<sub>0</sub>))", 1)
                pdf_tab("tab_sla", 0.24); pdf_fig("fig1b", 35); pdf_algo()
            if tag == "meth" and idx == 0: pdf_tab("tab_env", 0.28)
            if tag == "meth" and idx == 4: pdf_eq("J(x) = (&Sigma; x<sub>i</sub>)<sup>2</sup> / (n &middot; &Sigma; x<sub>i</sub><sup>2</sup>)", 2)
            if tag == "results" and idx == 0: pdf_fig("fig2", 39); pdf_tab("tab1", 0.38); pdf_tab("tab1_runs", 0.16); pdf_fig("fig3", 31)
            if tag == "results" and idx == 1: pdf_fig("fig4", 29); pdf_tab("tab2", 0.38)
            if tag == "results" and idx == 2: pdf_fig("fig5", 29); pdf_tab("tab3", 0.38)
            if tag == "results" and idx == 3:
                pdf_tab("tab_nn", 0.22); pdf_fig("fig6", 31); pdf_fig("fig7", 31); pdf_fig("fig8", 27); pdf_tab("tab_res", 0.22); pdf_fig("fig9", 29)

    story.append(Paragraph("REFERENCES", st_head))
    for ref in REFS:
        story.append(Paragraph(ref, st_ref))

    doc.build(story)
    pdf_doc = pymupdf.open("IEEE_Conference_Paper.pdf")
    pages = len(pdf_doc)
    pdf_doc.close()
    print(f"Saved IEEE_Conference_Paper.pdf (scale={fig_scale:.2f}, pages={pages})")
    return pages

if __name__ == "__main__":
    try:
        build_docx("IEEE_Conference_Paper_Final.docx")
    except PermissionError:
        print("WARNING: IEEE_Conference_Paper_Final.docx is locked; writing IEEE_Conference_Paper_Final_Updated.docx instead.")
        build_docx("IEEE_Conference_Paper_Final_Updated.docx")
    build_docx("IEEE_Conference_Paper.docx")
    for sc in [1.15, 1.10, 1.05, 1.00, 1.20]:
        if build_pdf(fig_scale=sc) == 6:
            break
