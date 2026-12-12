# Phase 10–11 Verification & Reproducibility Audit Report

## 1. Claim-to-Evidence Verification Matrix

| Paper Claim | Evidence Source | Verification Method | Status |
| :--- | :--- | :--- | :--- |
| Tenant SLA quotas (`STARTER` 60/10, `PRO` 600/100, `ENTERPRISE` 6000/1000) | `src/main/resources/db/migration/V2__create_rate_limit_tiers.sql` | Source inspection | **VERIFIED** |
| Rate-limiting, Redis CAS, and 3 fallback modes (`FAIL_CLOSED` 503, `FAIL_OPEN`, `LOCAL_FALLBACK` Caffeine) | `RateLimitService.java`, `RateLimitFilter.java`, `Bucket4jConfig.java` | Code inspection + `mvn test` (25/25 passed) | **VERIFIED** |
| RQ1 fault tolerance (3000 ms latency & hard outage burst) | `rq1_real_*.json`, `rq1_real_hard_outage.json`, `real_analysis_summary.json` | Toxiproxy + k6 execution + Python analysis | **VERIFIED** |
| RQ2a timing comparison (`MessageDigest.isEqual` vs `String.equals`) | `TimingBenchmarkMain.java`, `rq2a_real_timing.csv`, `real_analysis_summary.json` | 500x1000 batched JVM benchmark + Welch's t / Spearman | **VERIFIED** |
| RQ2b scalability (100, 10K, 1M keys) | `run_real_rq2b.py`, `rq2b_real_hit_*.json`, `rq2b_real_miss.csv`, `rq2b_real_pg_explain.csv` | k6 + PostgreSQL `EXPLAIN ANALYZE` | **VERIFIED** |
| RQ3 Noisy-neighbor isolation (`STARTER` 97.22% throttled, `PRO` 100% accepted) | `experiments_noisy_neighbor/raw/scenario_*.json` | 5 live k6 runs (3 repeated noisy) + pure-Python recalculation (`verify_noisy_neighbor.py`) | **VERIFIED** |
| Jain's Fairness Index (`0.9998` normal, `0.8853` mean noisy) | `experiments_noisy_neighbor/noisy_neighbor_summary.json` | Dual calculation (`analyze_noisy_neighbor.py` & `verify_noisy_neighbor.py`) | **VERIFIED** |
| `PRO` p99 latency & overhead (`18.73 ms` baseline, `31.37 ms` normal, `21.12 ms` mean noisy) | `experiments_noisy_neighbor/raw/scenario_*.json` | Dual calculation (`analyze_noisy_neighbor.py` & `verify_noisy_neighbor.py`) | **VERIFIED** |
| Container CPU & Memory footprint | `experiments_noisy_neighbor/raw/*_docker_stats.csv` | `docker stats --no-stream` at 1 s intervals across idle, A–C, recovery | **VERIFIED** |
| Final PDF strictly 6 pages | `IEEE_Conference_Paper.pdf` | Programmatic `pymupdf` check (`len(doc) == 6`) + visual page inspection | **VERIFIED** |

## 2. Reproducibility Instructions
1. Start Docker Desktop, then run `mvn test` (verifies all 25 unit and Testcontainers integration tests).
2. Run RQ1–RQ2b: `python run_real_rq1.py`, `python run_real_rq1_outage.py`, `python run_real_rq2b.py`, and `java -cp target/test-classes com.gateway.timing.TimingBenchmarkMain rq2a_real_timing.csv`.
3. Run RQ3 (Noisy-Neighbor + Docker stats): `python experiments_noisy_neighbor/run_noisy_neighbor.py`.
4. Analyze & verify: `python experiments_noisy_neighbor/analyze_noisy_neighbor.py` and `python experiments_noisy_neighbor/verify_noisy_neighbor.py`.
5. Build paper outputs: `python build_paper_outputs.py` (or compile `IEEE_Conference_Paper.tex` in Overleaf/TeXLive).
