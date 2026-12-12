# Software Requirements Specification (SRS)
## Multi-Tenant API Gateway and Distributed Token-Bucket Rate Limiter (`com.gateway:api-gateway`)

---

## Preliminary Pages

### Cover Page Metadata

| Field | Value |
|---|---|
| **Project Title** | MULTI-TENANT API GATEWAY AND DISTRIBUTED TOKEN-BUCKET RATE LIMITER (`com.gateway:api-gateway`) |
| **Document Title** | Software Requirements Specification (SRS) — MINI PROJECT (REVIEW 2) |
| **Author** | SHAILESH KUMAR G |
| **Register Number** | 212224220093 |
| **Degree & Branch** | BACHELOR OF TECHNOLOGY in INFORMATION TECHNOLOGY |
| **Institution** | SAVEETHA ENGINEERING COLLEGE, THANDALAM (An Autonomous Institution Affiliated to ANNA UNIVERSITY - CHENNAI 600 025) |
| **Supervisor** | `<<Supervisor Name with Designation>>` |
| **Head of the Department** | Dr. K. Suresh Kumar, M.Tech., Ph.D., Professor, Dept. of Information Technology |
| **Date** | DECEMBER 2026 |
| **Document Version** | 1.0 |
| **Standard Reference** | ISO/IEC/IEEE 29148:2018 |
| **Source Repository** | `d:\Mini_Project\api-gateway` (`com.gateway:api-gateway:0.0.1-SNAPSHOT`) |

---

### Bonafide Certificate

Certified that this Project report **"MULTI-TENANT API GATEWAY AND DISTRIBUTED TOKEN-BUCKET RATE LIMITER"** is the bonafide work of **SHAILESH KUMAR G (212224220093)**, who carried out this project work under my supervision.

- **SUPERVISOR:** `<<Supervisor Name with Designation>>`, Dept of Information Technology, Saveetha Engineering College, Thandalam, Chennai 602105
- **HEAD OF THE DEPARTMENT:** Dr. K. Suresh Kumar, M.Tech., Ph.D., Professor, Dept of Information Technology, Saveetha Engineering College, Thandalam, Chennai 602105

---

### Acknowledgement

I would like to express my heartfelt gratitude to our esteemed Founder President **Dr. N. M. Veeraiyan**, our President **Dr. Saveetha Rajesh**, our Director **Dr. S. Rajesh**, and the entire management team for providing the essential infrastructure.

I extend my sincere appreciation to our Principal, **Dr. V. Vijaya Chamundeeswari, M.Tech., Ph.D.**, for creating a supportive learning environment for this project.

I am very thankful to our Dean of ICT, **Mr. Obed Otto, M.E.**, for facilitating a conducive atmosphere that allowed me to complete my project successfully.

My thanks go to **Dr. K. Suresh Kumar, M.Tech., Ph.D.**, Professor and Head of the Department of Information Technology at Saveetha Engineering College, for his generous support and for providing the necessary resources for my project work.

I would also like to express my profound gratitude to my Supervisor, **`<<Supervisor Name with Designation>>`**, and my Project Coordinator **Dr. N.S. Gowri Ganesh**, Associate Professor at Saveetha Engineering College, for their invaluable guidance, suggestions, and constant encouragement, which were instrumental in the successful completion of this project. Their timely support and insights during the review process were greatly appreciated.

I am grateful to all my college faculty, staff, and technicians for their cooperation throughout the project. Finally, I wish to acknowledge my loving parents, friends, and well-wishers for their encouragement in helping me achieve this milestone.

---

### Abstract

This Software Requirements Specification (SRS) documents the **Multi-Tenant API Gateway and Distributed Token-Bucket Rate Limiter (`com.gateway:api-gateway`)** built with **Java 21** and **Spring Boot 4.1.0**. The system secures API access through a stateless Spring Security filter pipeline comprising `ApiKeyAuthFilter`, `ScopeValidationFilter`, and `RateLimitFilter`, alongside HTTP Basic-authenticated administrative endpoints (`/admin/**`). API keys are generated with 192 bits of entropy (`SecureRandom`), stored as irreversible SHA-256 hex digests in **PostgreSQL 16** (managed via **Flyway** migrations `V1`–`V6`), verified in constant time using `MessageDigest.isEqual()`, and cached in **Redis 7** (`ApiKeyMetadataCache`, 60-second TTL).

To protect PostgreSQL from invalid-key floods without locking out cached valid tenants sharing a NAT or reverse-proxy address, `PreAuthThrottleService` enforces a per-source-IP Token Bucket in **Caffeine** before database fallback. Distributed per-tenant rate limiting is implemented using **Bucket4j 8.19.0** (`refillGreedy`) backed by Redis Compare-And-Swap (`JedisBasedProxyManager`), isolating quotas per tenant (`bucket:tenant:{ownerId}`) across three seeded tiers (`STARTER`, `PRO`, `ENTERPRISE`) and supporting configurable Redis-failure fallback modes (`FAIL_CLOSED`, `FAIL_OPEN`, `LOCAL_FALLBACK`). Request telemetry is persisted asynchronously via `@Async` (`CallerRunsPolicy`) and aggregated nightly under **ShedLock** (`RedisLockProvider`). Unit tests across five test classes (20 tests) executed in this verification session passed with zero failures.

**Keywords:** API Gateway, Distributed Rate Limiting, Token Bucket, Bucket4j, Redis, PostgreSQL, Spring Boot, Multi-Tenant Isolation, Constant-Time Hashing, Pre-Authentication Throttling.

---

### Table of Contents

1. Introduction  
   1.1 Purpose  
   1.2 Scope  
   1.3 Project Overview  
   1.4 Intended Audience  
   1.5 Definitions and Abbreviations  
   1.6 References  
   1.7 Document Organization  
2. Overall Description  
   2.1 Product Perspective  
   2.2 Product Functions  
   2.3 Product Objectives  
   2.4 User Classes  
   2.5 Operating Environment  
   2.6 Design and Implementation Constraints  
   2.7 Assumptions and Dependencies  
   2.8 Out-of-Scope Features  
3. System Architecture  
   3.1 Architectural Overview  
   3.2 Architecture Diagram  
   3.3 Major Components and Responsibilities  
   3.4 Component Interactions  
   3.5 Request Processing Workflow  
   3.6 Technology Stack  
   3.7 Deployment Architecture  
4. Functional Requirements  
   4.1 Module 1: Authentication and Pre-Authentication Throttling  
   4.2 Module 2: API Key and Tenant Management  
   4.3 Module 3: Distributed Rate Limiting  
   4.4 Module 4: Usage Analytics and Scheduled Rollup  
   4.5 Module 5: Protected Demo Resource  
5. Non-Functional Requirements  
6. External Interface Requirements  
   6.1 User Interfaces  
   6.2 Software Interfaces  
   6.3 API Interfaces  
   6.4 Communication Interfaces  
   6.5 Hardware Interfaces  
7. Data Requirements  
   7.1 Data Models and Database Schema  
   7.2 Entity-Relationship Diagram  
   7.3 Data Storage, Retrieval, and Validation  
   7.4 Data Consistency, Retention, and Privacy  
8. Rate Limiting Mechanism  
   8.1 Rate Limiting Approach and Implemented Algorithm  
   8.2 Algorithm Working Principle  
   8.3 Request Evaluation Process  
   8.4 Request Acceptance, Rejection, and HTTP Headers  
   8.5 Time Window and Refill Management  
   8.6 Client and Tenant Identification  
   8.7 State Management and Resilience Fallback Modes  
   8.8 Concurrency Handling and Distributed Processing  
   8.9 Algorithmic Limitations and Implementation Trade-offs  
9. System Constraints and Limitations  
10. System Validation and Acceptance Criteria  
11. Testing Requirements  
12. Future Enhancements  
13. Appendices  
    - Appendix A: Glossary  
    - Appendix B: API Reference  
    - Appendix C: Requirement Traceability Matrix  
    - Appendix D: Assumptions and Open Questions  
    - Appendix E: Technical References  

---

### List of Figures

- **Figure 1:** System Architecture — Multi-Tenant API Gateway & Rate Limiter (`docs/SRS/figures/fig1_architecture.png`)
- **Figure 2:** Request Processing & Rate-Limiting Workflow (`docs/SRS/figures/fig2_request_flow.png`)
- **Figure 3:** Database Entity-Relationship Diagram — PostgreSQL Flyway V1–V6 (`docs/SRS/figures/fig3_er_diagram.png`)

### List of Tables

- **Table 1:** Abbreviations and Acronyms
- **Table 2:** User Classes
- **Table 3:** Technology Stack (Verified from `pom.xml` and `docker-compose.yml`)
- **Table 4:** Functional Requirements — Authentication and Pre-Authentication Throttling
- **Table 5:** Functional Requirements — API Key and Tenant Management
- **Table 6:** Functional Requirements — Distributed Rate Limiting
- **Table 7:** Functional Requirements — Usage Analytics and Scheduled Rollup
- **Table 8:** Functional Requirements — Protected Demo Resource
- **Table 9:** Non-Functional Requirements and Verification Status
- **Table 10:** Implemented HTTP API Endpoints
- **Table 11:** Database Schema Summary (Flyway V1–V6)
- **Table 12:** Seeded Rate-Limit Tiers (`V2__create_rate_limit_tiers.sql`)
- **Table 13:** Rate-Limit Fallback Modes (`RateLimitFallbackMode`)
- **Table 14:** JUnit Unit Tests Executed in This Session
- **Table 15:** Integration Tests and Load Scripts Identified in Repository
- **Table 16:** Proposed Future Enhancements
- **Table 17:** Requirement Traceability Matrix

### Abbreviations and Acronyms

| Term | Definition |
|---|---|
| **API** | Application Programming Interface |
| **CAS** | Compare-And-Swap |
| **CRUD** | Create, Read, Update, Delete |
| **DB** | Database (PostgreSQL) |
| **DTO** | Data Transfer Object |
| **ER** | Entity-Relationship |
| **HTTP** | Hypertext Transfer Protocol |
| **IP** | Internet Protocol |
| **JPA** | Jakarta Persistence API |
| **JSON** | JavaScript Object Notation |
| **JVM** | Java Virtual Machine |
| **NAT** | Network Address Translation |
| **RBAC** | Role-Based Access Control |
| **REST** | Representational State Transfer |
| **SHA-256** | Secure Hash Algorithm 256-bit |
| **SRS** | Software Requirements Specification |
| **TBD** | To Be Determined |
| **TTL** | Time To Live |
| **XFF** | `X-Forwarded-For` HTTP Header |

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the implemented architecture, functional requirements, non-functional characteristics, external interfaces, data models, and rate-limiting mechanisms of the **Multi-Tenant API Gateway (`com.gateway:api-gateway`)** research project. Every requirement and technical claim in this document is derived strictly from verified inspection of the project source code, Flyway database migrations, configuration files, and test suites.

### 1.2 Scope
The software is a standalone Java 21 / Spring Boot 4.1.0 web application that provides:
- API-key authentication (`X-API-Key` header) using SHA-256 hashing and constant-time comparison (`HashUtil.java`).
- Pre-authentication per-IP invalid-attempt throttling (`PreAuthThrottleService.java`).
- Scope-based authorization (`ScopeValidationFilter.java`) for `/v1/` endpoints.
- Distributed multi-tenant Token Bucket rate limiting (`RateLimitService.java`, `RateLimitFilter.java`) backed by Redis (`JedisBasedProxyManager`) with configurable failure-fallback modes (`FAIL_CLOSED`, `FAIL_OPEN`, `LOCAL_FALLBACK`).
- Administrative REST endpoints (`/admin/**`) protected by HTTP Basic Authentication for API-key lifecycle management, tenant tier assignment, and usage rollup/reporting.
- Asynchronous request usage logging (`UsageLoggerService.java`) and distributed-locked nightly rollup aggregation (`RollupScheduler.java`, `RollupService.java`).

### 1.3 Project Overview
The project (`pom.xml`, `README.md`) implements a multi-tenant API gateway control and data plane in a single Spring Boot service. Incoming API requests to `/v1/example-resource` pass through a custom Spring Security filter chain (`ApiKeyAuthFilter` -> `ScopeValidationFilter` -> `RateLimitFilter`) before reaching `DemoResourceController`. Rate-limit state is shared across gateway instances via Redis using Bucket4j CAS operations, while API-key metadata is cached in Redis (`ApiKeyMetadataCache`, 60-second TTL) to reduce PostgreSQL lookups.

### 1.4 Intended Audience
- Academic evaluators and project supervisors reviewing the design and implementation.
- Software architects and developers maintaining or extending the `com.gateway` codebase.
- Researchers inspecting the rate-limiting, cache-consistency, and fault-tolerance mechanisms.

### 1.5 Definitions and Abbreviations
Refer to the **Abbreviations and Acronyms** table in the Preliminary Pages and **Appendix A: Glossary**.

### 1.6 References
- `pom.xml` — Maven build and dependency descriptor.
- `README.md` — Project overview and quick-start documentation.
- `docker-compose.yml`, `Dockerfile`, `proxy.json` — Containerized runtime and Toxiproxy fault-injection configuration.
- `src/main/resources/db/migration/V1__init.sql` through `V6__create_tenants_table.sql` — PostgreSQL schema migrations.
- `src/main/java/com/gateway/**` — Application source code.
- `src/test/java/com/gateway/**` and `load-tests/*.js` — Automated tests and k6 load scripts.

### 1.7 Document Organization
Section 2 describes the product perspective, user classes, operating environment, and constraints. Section 3 details the system architecture and request workflow. Section 4 specifies all verified functional requirements. Section 5 evaluates non-functional requirements. Section 6 documents external interfaces and HTTP APIs. Section 7 covers data models and PostgreSQL schemas. Section 8 provides an in-depth analysis of the rate-limiting mechanism. Sections 9–12 cover limitations, validation, testing, and proposed future enhancements. Section 13 contains appendices including the Requirement Traceability Matrix.

---

## 2. Overall Description

### 2.1 Product Perspective
The system is a self-contained Spring Boot 4.1.0 HTTP service (`ApiGatewayApplication.java`) backed by PostgreSQL 16 (persistent storage) and Redis 7 (distributed rate-limit buckets, API-key metadata cache, and ShedLock distributed scheduler locks). It does not proxy to external upstream microservices; instead, it exposes a built-in protected resource (`/v1/example-resource`) and administrative endpoints (`/admin/**`).

### 2.2 Product Functions
Based on source inspection, the system implements five core functional groups:
1. **API-Key Authentication & Pre-Auth Throttling:** Validates `X-API-Key` credentials against Redis cache and PostgreSQL, enforces constant-time SHA-256 verification, lazily upgrades legacy 12-character prefixes to 20-character prefixes, and throttles repeated invalid attempts per source IP.
2. **Scope Authorization:** Verifies that authenticated keys possess the `"read"` scope for `/v1/` routes.
3. **Distributed Tenant Rate Limiting:** Evaluates per-tenant Token Bucket quotas in Redis via Bucket4j, attaches `X-RateLimit-*` and `Retry-After` headers, and applies configurable fallback behavior (`FAIL_CLOSED`, `FAIL_OPEN`, `LOCAL_FALLBACK`) or `DISABLED` bypass.
4. **Administrative Key, Tenant & Usage Management:** Allows an authenticated administrator to create, list, and revoke API keys, update a tenant's authoritative tier (with cache and bucket invalidation), trigger usage rollups, and query daily usage summaries.
5. **Asynchronous Usage Logging & Nightly Rollup:** Persists per-request usage events asynchronously via a bounded thread pool (`CallerRunsPolicy`) and aggregates daily metrics while purging events older than 30 days.

### 2.3 Product Objectives
- Enforce per-tenant rate limits across multiple application instances using Redis (`RateLimitService.java`, `Bucket4jConfig.java`).
- Protect PostgreSQL from brute-force or invalid API-key floods using a pre-authentication per-IP throttle without locking out cached valid tenants behind shared NAT/proxies (`ApiKeyAuthFilter.java`, `PreAuthThrottleService.java`).
- Provide configurable resilience modes when Redis is unavailable (`RateLimitFallbackMode.java`).
- Prevent timing side-channel leaks during API-key hash verification (`HashUtil.java`).

### 2.4 User Classes

| User Class | Authentication Mechanism | Permitted Operations | Evidence |
|---|---|---|---|
| **Gateway Administrator** | HTTP Basic Auth (`ROLE_ADMIN`, default `admin:admin`) | Create/list/revoke API keys, update tenant tiers, trigger rollups, view daily usage summaries under `/admin/**` | `SecurityConfig.java`, `AdminApiKeyController.java`, `AdminTenantController.java`, `RollupTriggerController.java`, `UsageSummaryController.java` |
| **API Client / Tenant** | `X-API-Key` HTTP header | Access `/v1/example-resource` (requires `"read"` scope and available rate-limit tokens) | `ApiKeyAuthFilter.java`, `ScopeValidationFilter.java`, `RateLimitFilter.java`, `DemoResourceController.java` |

### 2.5 Operating Environment
- **Runtime:** Java 21 (`pom.xml`), Eclipse Temurin 21 JRE Alpine (`Dockerfile`).
- **Framework:** Spring Boot 4.1.0, Spring Security, Spring Data JPA, Flyway.
- **Data Stores:** PostgreSQL 16 (`postgres:16-alpine`), Redis 7 (`redis:7-alpine`).
- **Fault Injection (Optional / Dev):** Shopify Toxiproxy `2.9.0` (`docker-compose.yml`, `proxy.json`).
- **Containerization:** Docker and Docker Compose (`Dockerfile`, `docker-compose.yml`).

### 2.6 Design and Implementation Constraints
- **Fixed Filter Order:** `ApiKeyAuthFilter` -> `ScopeValidationFilter` -> `RateLimitFilter` (`SecurityConfig.java`).
- **Hardcoded Protected Route & Scope:** `ScopeValidationFilter` only checks `/v1/` URIs for the hardcoded `"read"` scope.
- **Hardcoded Admin Credentials in Config:** `application.properties` configures a single static user (`admin` / `admin`, `ROLE_ADMIN`).
- **PostgreSQL-Specific SQL:** Flyway migrations and `UsageRollupRepository.rollupDay()` use PostgreSQL `TEXT[]`, `BIGSERIAL`, `ON CONFLICT ... DO UPDATE`, and `DATE()` native SQL.
- **Jedis Client Exclusivity:** `pom.xml` explicitly excludes `lettuce-core` and configures `spring.data.redis.client-type=jedis`.

### 2.7 Assumptions and Dependencies
- **Dependencies:** Spring Boot 4.1.0, Bucket4j 8.19.0 (`bucket4j_jdk17-core`, `bucket4j_jdk17-redis-common`, `bucket4j_jdk17-jedis`), Jedis, Caffeine, ShedLock 5.10.0 (`shedlock-spring`, `shedlock-provider-redis-spring`), PostgreSQL driver, Flyway, Lombok.
- **Assumptions:** PostgreSQL is reachable at startup for Flyway migration and JPA schema validation (`spring.jpa.hibernate.ddl-auto=validate`). Redis is expected for distributed rate limiting, metadata caching, and ShedLock coordination, though the gateway degrades gracefully on Redis failure according to `gateway.ratelimit.fallback-mode`.

### 2.8 Out-of-Scope Features
The following features were explicitly checked and are **Not Implemented** in this project:
- Dynamic upstream reverse-proxy routing (e.g., Spring Cloud Gateway routes).
- Administrative web UI / dashboard.
- Runtime CRUD API for creating or editing `rate_limit_tiers`.
- Multiple rate-limiting algorithms (Sliding Window, Fixed Window, Leaky Bucket).
- OAuth2 / JWT authentication.

---

## 3. System Architecture

### 3.1 Architectural Overview
The application follows a layered Spring Boot monolith architecture with two distinct `SecurityFilterChain` pipelines (`SecurityConfig.java`):
1. **Admin Chain (`@Order(1)`):** Matches `/admin/**`, enforces `ROLE_ADMIN` via HTTP Basic Authentication, and routes to four REST controllers.
2. **API Chain (`@Order(2)`):** Matches all other paths, disables CSRF/session state, and executes three custom `OncePerRequestFilter` instances instantiated directly inside `SecurityConfig` (to avoid global servlet registration): `ApiKeyAuthFilter`, `ScopeValidationFilter`, and `RateLimitFilter`.

### 3.2 Architecture Diagram

![System Architecture Diagram](figures/fig1_architecture.png)

*Figure 1: System Architecture — Multi-Tenant API Gateway & Rate Limiter (verified from `SecurityConfig.java`, `com.gateway.*` packages, and `docker-compose.yml`).*

### 3.3 Major Components and Responsibilities

| Component | Package / File | Verified Responsibility |
|---|---|---|
| **SecurityConfig** | `com.gateway.auth.security.SecurityConfig` | Defines `adminFilterChain` (`/admin/**`) and `apiFilterChain` filter ordering. |
| **ApiKeyAuthFilter** | `com.gateway.auth.filter.ApiKeyAuthFilter` | Extracts `X-API-Key`, resolves client IP, checks `ApiKeyMetadataCache`, enforces `PreAuthThrottleService`, and delegates DB verification to `ApiKeyService`. |
| **ScopeValidationFilter** | `com.gateway.auth.filter.ScopeValidationFilter` | Enforces presence of `"read"` scope on `/v1/**` requests. |
| **RateLimitFilter** | `com.gateway.ratelimit.filter.RateLimitFilter` | Invokes `RateLimitService.evaluate()`, sets `X-RateLimit-*` and `Retry-After` headers, and returns `429` or `503` on rejection. |
| **RateLimitService** | `com.gateway.ratelimit.service.RateLimitService` | Executes Token Bucket consumption via `JedisBasedProxyManager` (Redis) and handles `FAIL_CLOSED`, `FAIL_OPEN`, `LOCAL_FALLBACK`, and `DISABLED` modes. |
| **PreAuthThrottleService** | `com.gateway.auth.service.PreAuthThrottleService` | Resolves client IP (with trusted-proxy `X-Forwarded-For` support) and enforces per-IP failure Token Buckets in Caffeine. |
| **ApiKeyService** | `com.gateway.apikey.service.ApiKeyService` | Generates keys (`KeyGenerator`), hashes keys (`HashUtil`), manages tenant tier binding, verifies keys (cache + DB + legacy 12-char migration), and revokes keys. |
| **ApiKeyMetadataCache** | `com.gateway.apikey.service.ApiKeyMetadataCache` | Redis JSON cache (`apikey:meta:{prefix}`, 60s TTL) with silent degradation on Redis errors. |
| **TierService** | `com.gateway.ratelimit.service.TierService` | Reads `RateLimitTier` definitions from PostgreSQL (`rate_limit_tiers`). |
| **UsageLoggerService** | `com.gateway.usage.service.UsageLoggerService` | Asynchronously persists `UsageEvent` records using `usageLogExecutor` (`CallerRunsPolicy`). |
| **RollupScheduler & RollupService** | `com.gateway.usage.scheduler.RollupScheduler`, `RollupService` | Runs daily at 02:00 AM under ShedLock (`nightlyRollupJob`), aggregates yesterday's events into `usage_daily_rollup`, and deletes events older than 30 days. |
| **GlobalExceptionHandler** | `com.gateway.common.handler.GlobalExceptionHandler` | Maps `MethodArgumentNotValidException` (400), `IllegalArgumentException` (400/404), and generic `Exception` (500) to JSON responses. |

### 3.4 Component Interactions
1. `ApiKeyAuthFilter` calls `PreAuthThrottleService.resolveClientIp()` and `ApiKeyService.verifyFromCacheOnly()`. On cache miss, it checks `PreAuthThrottleService.isThrottled()` before calling `ApiKeyService.verify()`.
2. `RateLimitFilter` reads the `API_KEY` request attribute set by `ApiKeyAuthFilter` and calls `RateLimitService.evaluate(apiKey)`.
3. `RateLimitService` fetches tier configuration from `TierService.getTier()` and evaluates a Bucket4j `Bucket` via `JedisBasedProxyManager` (or `localBuckets` Caffeine cache in `LOCAL_FALLBACK`).
4. `AdminTenantController` -> `ApiKeyService.updateTenantTier()` updates `TenantRepository` and `ApiKeyRepository`, evicts `ApiKeyMetadataCache`, and calls `RateLimitService.invalidateTenantBucket()`.
5. `DemoResourceController` invokes `UsageLoggerService.logUsage()`, which executes on `usageLogExecutor` (`AsyncConfig.java`).

### 3.5 Request Processing Workflow

![Request Processing Workflow](figures/fig2_request_flow.png)

*Figure 2: Request Processing & Rate-Limiting Workflow for `/v1/example-resource` (verified from `ApiKeyAuthFilter.java`, `ScopeValidationFilter.java`, `RateLimitFilter.java`, `RateLimitService.java`, and `DemoResourceController.java`).*

### 3.6 Technology Stack

| Layer | Technology / Library | Version (from `pom.xml` / `docker-compose.yml`) |
|---|---|---|
| Language | Java | 21 |
| Application Framework | Spring Boot (`spring-boot-starter-parent`) | 4.1.0 |
| Web & Security | `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-validation` | Managed by Spring Boot 4.1.0 |
| Persistence & Migrations | `spring-boot-starter-data-jpa`, `spring-boot-starter-flyway`, `flyway-database-postgresql`, `postgresql` | Managed by Spring Boot 4.1.0 |
| Rate Limiting | Bucket4j (`bucket4j_jdk17-core`, `bucket4j_jdk17-redis-common`, `bucket4j_jdk17-jedis`) | 8.19.0 |
| Caching & Redis Client | Caffeine, Jedis (`redis.clients:jedis`), `spring-boot-starter-data-redis` | Managed by Spring Boot 4.1.0 |
| Distributed Lock | ShedLock (`shedlock-spring`, `shedlock-provider-redis-spring`) | 5.10.0 |
| Database & Cache Servers | PostgreSQL (`postgres:16-alpine`), Redis (`redis:7-alpine`) | 16 / 7 |
| Testing | JUnit 5, Mockito, Testcontainers (`1.21.4`), k6 (`load-tests/*.js`) | Testcontainers 1.21.4 |

### 3.7 Deployment Architecture
`docker-compose.yml` defines four services:
- `app`: Built from `Dockerfile` (multi-stage Maven 3.9 + Temurin 21 JRE Alpine), exposed on port `8080`, configured via environment variables (`SPRING_DATASOURCE_URL`, `SPRING_DATA_REDIS_HOST`, `SPRING_DATA_REDIS_PORT`, `GATEWAY_RATELIMIT_FALLBACK_MODE`, `GATEWAY_RATELIMIT_ENABLED`, `GATEWAY_REDIS_TIMEOUT_MS`).
- `postgres`: `postgres:16-alpine`, database `gateway`, port `5433:5432`, persistent volume `pgdata`, healthcheck via `pg_isready`.
- `redis`: `redis:7-alpine`, healthcheck via `redis-cli ping`.
- `toxiproxy`: `ghcr.io/shopify/toxiproxy:2.9.0`, ports `8474` and `26379`, configured via `proxy.json` (`redis_proxy` -> `redis:6379`) for fault-injection testing.

---

## 4. Functional Requirements

### 4.1 Module 1: Authentication and Pre-Authentication Throttling

| ID | Name | Description | Input | Processing | Output | Priority | Preconditions | Postconditions | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| **FR-001** | API Key Extraction & Format Validation | System extracts `X-API-Key` header and rejects missing or short keys (< 20 chars). | HTTP request with `X-API-Key` header | Checks `rawKey == null \|\| rawKey.length() < 20`. Checks/records failure in `PreAuthThrottleService`. | `401 Unauthorized` (`{"error": "Missing or invalid API key"}`) or `429` if IP throttled. | High | Request routed through `apiFilterChain`. | Request terminated before DB lookup. | **Implemented (Integration test not executed)** | `ApiKeyAuthFilter.java:43-58`; `AuthFlowIntegrationTest.java` |
| **FR-002** | Cache-First API Key Verification | System verifies `X-API-Key` against Redis metadata cache before checking pre-auth IP throttle. | `rawKey` (>= 20 chars) | Calls `verifyFromCacheOnly(rawKey)` using 20-char prefix (`apikey:meta:{prefix}`). Verifies not revoked and constant-time SHA-256 hash match. | `HIT_VALID` attaches `API_KEY` attribute; `HIT_INVALID` triggers failure throttle/401; `MISS` proceeds to pre-auth check. | High | Redis reachable (if unreachable, returns `MISS`). | Valid cached tenants bypass IP exhaustion lockouts. | **Implemented (Integration test not executed)** | `ApiKeyAuthFilter.java:61-76`, `ApiKeyService.java:112-126`; `PreAuthThrottleIntegrationTest.java` |
| **FR-003** | Pre-Authentication IP Failure Throttling | System throttles repeated invalid authentication attempts per client IP before querying PostgreSQL. | Resolved client IP (`PreAuthThrottleService.resolveClientIp`) | Evaluates per-IP Caffeine Token Bucket (`burst=15`, `30/min` default). Ignores `X-Forwarded-For` unless `trust-forwarded-for=true` and peer is in `trusted-proxies`. | `429 Too Many Requests` with `Retry-After` header and `{"error": "Too many invalid authentication attempts"}`. | High | `gateway.auth.pre-auth-throttle.enabled=true` | Throttled invalid requests execute zero PostgreSQL queries. | **Tested** | `PreAuthThrottleService.java:58-131`, `ApiKeyAuthFilter.java:78-92`; `PreAuthThrottleUnitTest.java`, `PreAuthThrottleIntegrationTest.java` |
| **FR-004** | Database Key Verification & Lazy Legacy Migration | On cache miss, system verifies key against PostgreSQL, enforces tenant tier, and lazily upgrades 12-char legacy prefixes to 20-char prefixes. | `rawKey` | Queries `findByKeyPrefix(20-char)`, falls back to 12-char legacy prefix, checks `!revoked`, verifies SHA-256 via `MessageDigest.isEqual()`, loads authoritative tier from `tenants`, upgrades prefix in `PROPAGATION_REQUIRES_NEW` tx, populates Redis cache (60s TTL). | `Optional<ApiKey>` attached to `API_KEY` attribute, or `401 Unauthorized`. | High | Pre-auth IP throttle not exhausted. | Legacy key upgraded to 20-char prefix; cache populated. | **Tested** | `ApiKeyService.java:167-275`, `HashUtil.java:22-29`; `LegacyApiKeyMigrationIntegrationTest.java`, `HashUtilTest.java`, `TimingAttackTest.java` |
| **FR-005** | Endpoint Scope Authorization | System enforces `"read"` scope on `/v1/**` requests. | `HttpServletRequest` URI and `API_KEY` attribute | Checks `request.getRequestURI().startsWith("/v1/")` and `Arrays.asList(apiKey.getScopes()).contains("read")`. | `401` if `API_KEY` missing; `403 Forbidden` (`{"error": "Missing required scope: read"}`) if scope absent; else continues chain. | High | `ApiKeyAuthFilter` executed. | Unauthorized scope requests blocked before rate limiting. | **Implemented (Integration test not executed)** | `ScopeValidationFilter.java:26-54`; `AuthFlowIntegrationTest.java` |
| **FR-006** | Admin HTTP Basic Authentication | System restricts `/admin/**` endpoints to users with `ROLE_ADMIN`. | HTTP Basic `Authorization` header | `adminFilterChain` (`@Order(1)`) authenticates against configured Spring Security user (`admin`). | `401 Unauthorized` if unauthenticated; proceeds to admin controller if `ROLE_ADMIN`. | High | Request path matches `/admin/**`. | Unauthenticated admin access blocked. | **Implemented (Integration test not executed)** | `SecurityConfig.java:41-51`; `AdminCrudIntegrationTest.java` |

### 4.2 Module 2: API Key and Tenant Management

| ID | Name | Description | Input | Processing | Output | Priority | Preconditions | Postconditions | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| **FR-007** | Create API Key | Administrator creates a new API key bound to a tenant (`ownerId`), tier, and scopes. | `ApiKeyCreateRequest` (`ownerId`, `tier`, `scopes[]`) | Validates tier via `TierService.getTier()`. Creates `Tenant` row if absent, or rejects if existing tenant has different tier. Generates `sk_live_` + 24-byte Base64URL key (`KeyGenerator`), stores 20-char prefix and SHA-256 hash. | `201 Created` `{"apiKey": "<rawKey>"}` or `400 Bad Request` on validation/tier mismatch. | High | Valid `ROLE_ADMIN` credentials; valid tier in `rate_limit_tiers`. | Raw key returned once; hash stored in `api_keys`. | **Implemented (Integration test not executed)** | `AdminApiKeyController.java:22-30`, `ApiKeyService.java:77-105`, `KeyGenerator.java:13-21`; `AdminCrudIntegrationTest.java`, `TenantQuotaIsolationIntegrationTest.java` |
| **FR-008** | List API Keys | Administrator retrieves metadata for all API keys without exposing hashes. | `GET /admin/api-keys` | Calls `apiKeyRepository.findAll()` and maps to `ApiKeyResponse` (`id`, `ownerId`, `tier`, `scopes`, `revoked`, `createdAt`). | `200 OK` JSON array of `ApiKeyResponse`. | Medium | Valid `ROLE_ADMIN` credentials. | Key hashes are never serialized. | **Implemented (Integration test not executed)** | `AdminApiKeyController.java:38-41`, `ApiKeyService.java:289-304`; `AdminCrudIntegrationTest.java` |
| **FR-009** | Revoke API Key | Administrator revokes an API key and immediately evicts its Redis cache entry. | Path variable `id` (`DELETE /admin/api-keys/{id}`) | Loads `ApiKey` (throws `IllegalArgumentException` -> `404` if missing), sets `revoked=true`, saves to PostgreSQL, calls `metadataCache.evict(prefix)`. | `204 No Content` or `404 Not Found`. | High | Valid `ROLE_ADMIN` credentials. | Revoked key rejected on subsequent requests (subject to Redis availability). | **Implemented (Integration test not executed)** | `AdminApiKeyController.java:32-36`, `ApiKeyService.java:279-286`; `AdminCrudIntegrationTest.java`, `ApiKeyCacheIntegrationTest.java`, `RevocationConsistencyTest.java` |
| **FR-010** | Update Tenant Tier | Administrator upgrades or downgrades a tenant's authoritative tier and invalidates cached keys and rate-limit buckets. | `ownerId` + `TierUpdateRequest` (`tier`) | Validates tier, upserts `tenants` row, updates all `api_keys` for `ownerId`, evicts `metadataCache` for each key, calls `rateLimitService.invalidateTenantBucket(ownerId)`. | `200 OK` `{"ownerId": <id>, "tier": "<tier>"}` or `400 Bad Request`. | High | Valid `ROLE_ADMIN` credentials; valid tier name. | Subsequent requests use the new tier quota immediately. | **Implemented (Integration test not executed)** | `AdminTenantController.java:23-29`, `ApiKeyService.java:145-161`, `RateLimitService.java:62-73`; `TenantQuotaIsolationIntegrationTest.java` |

### 4.3 Module 3: Distributed Rate Limiting

| ID | Name | Description | Input | Processing | Output | Priority | Preconditions | Postconditions | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| **FR-011** | Distributed Token-Bucket Rate Evaluation | System evaluates each authenticated API request against the tenant's Token Bucket in Redis. | `ApiKey` from `API_KEY` request attribute | Resolves tier via `TierService.getTier()`. Resolves key `bucket:tenant:{ownerId}` (or `bucket:{id}` if `ownerId` is null). Executes `bucket.tryConsumeAndReturnRemaining(1)` via `JedisBasedProxyManager`. | `RateLimitResult` (`allowed`, `serviceUnavailable`, `limit`, `remaining`, `retryAfterSeconds`, `mode="REDIS"`). | High | `gateway.ratelimit.enabled=true`, Redis available. | Token consumed if available; `429` returned with `Retry-After` if exhausted. | **Tested** | `RateLimitService.java:52-101,119-133`, `RateLimitFilter.java:39-63`; `RateLimitServiceTest.java`, `FullAuthFlowIntegrationTest.java`, `TenantQuotaIsolationIntegrationTest.java` |
| **FR-012** | Rate-Limit Response Headers | System attaches rate-limit metadata headers to API responses. | `RateLimitResult` | Sets `X-RateLimit-Mode`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `Retry-After` (on `429`/`503`). | HTTP response headers on allowed and rejected responses. | Medium | Request evaluated by `RateLimitFilter`. | Clients receive mode, limit, remaining tokens, and retry delay. | **Implemented (Integration test not executed)** | `RateLimitFilter.java:40-62`; `FullAuthFlowIntegrationTest.java`, `TenantQuotaIsolationIntegrationTest.java` |
| **FR-013** | Redis Failure Fallback Handling | System applies configured fallback mode when Redis throws an exception during rate-limit evaluation. | `Exception` from `proxyManager` + `gateway.ratelimit.fallback-mode` | Switches on `RateLimitFallbackMode`: `FAIL_CLOSED` -> `503` (`serviceUnavailable=true`); `FAIL_OPEN` -> allow (`mode="FAIL_OPEN"`); `LOCAL_FALLBACK` -> evaluate per-JVM Caffeine `localBuckets` (`mode="LOCAL_FALLBACK"`). | `RateLimitResult` according to active fallback policy. | High | Redis connection failure or timeout. | Predictable degradation (`503`, open, or local enforcement). | **Tested** | `RateLimitService.java:96-117`, `RateLimitFallbackMode.java`; `RateLimitServiceTest.java` |
| **FR-014** | Rate-Limit Feature Toggle | System bypasses Redis and allows requests when rate limiting is disabled. | `gateway.ratelimit.enabled=false` | Checks `if (!rateLimitEnabled)` in `RateLimitService.evaluate()`. | `RateLimitResult(true, false, limit, limit, 0, "DISABLED")`. | Low | Property `gateway.ratelimit.enabled` set to `false`. | All authenticated requests pass rate-limit filter. | **Tested** | `RateLimitService.java:86-88`; `RateLimitServiceTest.java:157-169` |

### 4.4 Module 4: Usage Analytics and Scheduled Rollup

| ID | Name | Description | Input | Processing | Output | Priority | Preconditions | Postconditions | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| **FR-015** | Asynchronous Usage Event Logging | System persists request telemetry to `usage_events` asynchronously without failing the client request. | `UsageEvent` (`apiKeyId`, `endpoint`, `httpMethod`, `statusCode`, `responseTimeMs`) | `@Async("usageLogExecutor")` saves `UsageEvent` via `UsageEventRepository`; catches and logs any `Exception`. | Persisted row in `usage_events` (or logged error on failure). | Medium | Request reached `DemoResourceController`. | Client response is decoupled from DB write latency/errors. | **Tested** | `UsageLoggerService.java:18-28`, `AsyncConfig.java:15-28`; `UsageLoggerServiceTest.java` |
| **FR-016** | Nightly Usage Rollup & Retention Cleanup | System aggregates previous day's `usage_events` into `usage_daily_rollup` and deletes events older than 30 days. | Cron `0 0 2 * * *` (02:00 AM) or `POST /admin/rollup` | `RollupScheduler` acquires Redis ShedLock (`nightlyRollupJob`, 15m max, 30s min) and calls `RollupService.rollupYesterday()`. Executes native PostgreSQL `INSERT ... ON CONFLICT DO UPDATE` and `DELETE FROM UsageEvent WHERE createdAt < cutoff`. | Updated `usage_daily_rollup` rows; old `usage_events` purged. | Medium | PostgreSQL available; Redis available for `@Scheduled` ShedLock. | Single-instance execution of nightly rollup; 30-day retention enforced. | **Implemented** | `RollupScheduler.java:17-32`, `RollupService.java:19-31`, `UsageRollupRepository.java:17-41`, `RollupTriggerController.java:17-21`, `SchedulingConfig.java`. *(No automated unit/integration test found)* |
| **FR-017** | Query Daily Usage Summary | Administrator retrieves daily rolled-up usage statistics for an API key. | `GET /admin/usage/{apiKeyId}` | Calls `usageRollupRepository.findByApiKeyIdOrderByDayDesc(apiKeyId)`. | `200 OK` JSON array of `UsageDailyRollup`. | Low | Valid `ROLE_ADMIN` credentials. | Daily counts, error counts, and avg latency returned. | **Implemented** | `UsageSummaryController.java:21-24`. *(No automated unit/integration test found)* |

### 4.5 Module 5: Protected Demo Resource

| ID | Name | Description | Input | Processing | Output | Priority | Preconditions | Postconditions | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| **FR-018** | Protected Demo Endpoint | System serves a sample protected endpoint that records execution latency and triggers async usage logging. | `GET /v1/example-resource` with valid `API_KEY` | Measures start/end time in ms, constructs `UsageEvent` (`statusCode=200`), calls `usageLoggerService.logUsage(event)`. | `200 OK` body `"Success"`. | High | Passed `ApiKeyAuthFilter`, `ScopeValidationFilter`, and `RateLimitFilter`. | Response returned and usage event queued. | **Implemented (Integration test not executed)** | `DemoResourceController.java:21-45`; `AuthFlowIntegrationTest.java`, `FullAuthFlowIntegrationTest.java` |

---

## 5. Non-Functional Requirements

Per strict evidence rules, no unverified benchmark numbers or SLA percentages are claimed. Each non-functional requirement is classified by its actual verification state in the codebase.

| NFR ID | Category | Requirement / Implemented Characteristic | Verification Classification | Supporting Evidence / Notes |
|---|---|---|---|---|
| **NFR-001** | Security (Cryptographic Hashing) | API keys must be generated with 192 bits of cryptographic entropy (`SecureRandom`) and stored as irreversible SHA-256 hex digests, never in plaintext. | **Tested** | `KeyGenerator.java:11-20` (24 random bytes), `HashUtil.java:11-20`; `HashUtilTest.java`, `AdminCrudIntegrationTest.java` (verifies `keyHash` omitted from list API). |
| **NFR-002** | Security (Timing-Attack Resistance) | API-key hash comparison must execute in constant time using `MessageDigest.isEqual()`. | **Tested** | `HashUtil.java:22-29`; `TimingAttackTest.java` (2/2 tests passed in this session). |
| **NFR-003** | Security (Pre-Auth DoS & NAT Safety) | Repeated invalid `X-API-Key` attempts must be throttled per IP before PostgreSQL queries, while cached valid tenants behind the same IP remain unaffected. | **Tested** | `ApiKeyAuthFilter.java:60-93`, `PreAuthThrottleService.java`; `PreAuthThrottleUnitTest.java` (3/3 passed), `PreAuthThrottleIntegrationTest.java` (implemented, not executed in this session). |
| **NFR-004** | Security (Proxy Header Spoofing) | `X-Forwarded-For` must be ignored unless `gateway.auth.trust-forwarded-for=true` and the immediate peer is in `gateway.auth.trusted-proxies`. | **Tested** | `PreAuthThrottleService.java:58-75`; `PreAuthThrottleUnitTest.java:13-30` (passed). |
| **NFR-005** | Fault Tolerance & Availability | Rate-limit evaluation must degrade deterministically when Redis fails (`FAIL_CLOSED`, `FAIL_OPEN`, `LOCAL_FALLBACK`). | **Tested** | `RateLimitService.java:96-117`; `RateLimitServiceTest.java` (passed with mocked Redis exception). Real network-fault k6/Toxiproxy scripts exist (`rq1-fault-injection.js`, `docker-compose.yml`), not executed in this session. |
| **NFR-006** | Concurrency & Backpressure | Asynchronous usage logging must use a bounded queue (capacity 500, 4–8 threads) with `CallerRunsPolicy` backpressure, and logging failures must not propagate. | **Partially Tested** | `AsyncConfig.java:16-28`, `UsageLoggerService.java:18-28`; `UsageLoggerServiceTest.java` verifies exception suppression (2/2 passed). Queue saturation/backpressure under load is **Implemented but Untested** in JUnit. |
| **NFR-007** | Distributed Coordination | Nightly rollup scheduling must use Redis-backed ShedLock (`nightlyRollupJob`) to prevent duplicate execution across instances. | **Implemented (Untested)** | `SchedulingConfig.java:14-19`, `RollupScheduler.java:18-24`. No automated multi-instance scheduler test found. |
| **NFR-008** | Performance & Latency | `README.md` states a `<5 ms` target overhead per request for auth and rate limiting under local conditions. | **Not Evaluated in This Session** | `README.md:131`. No automated JUnit latency assertion exists; benchmark scripts exist in root/load-tests but were not executed here. |
| **NFR-009** | Scalability | Distributed rate-limit state is externalized to Redis; however, `PreAuthThrottleService` and `LOCAL_FALLBACK` use local Caffeine caches. | **Partially Implemented / Not Evaluated** | `RateLimitService.java:27-30`, `PreAuthThrottleService.java:30,44-47`. Multi-instance scaling behavior is not verified by automated tests in this session. |

---

## 6. External Interface Requirements

### 6.1 User Interfaces
**Not Applicable.** No graphical user interface or web dashboard is implemented in the project.

### 6.2 Software Interfaces
- **PostgreSQL 16 (JDBC / Spring Data JPA / Flyway):** Connected via `spring.datasource.url` (`jdbc:postgresql://localhost:5433/gateway` in `application.properties`, `jdbc:postgresql://postgres:5432/gateway` in `docker-compose.yml`). Schema validated via `spring.jpa.hibernate.ddl-auto=validate` against Flyway migrations `V1`–`V6`.
- **Redis 7 (Jedis 5 / Spring Data Redis):** Connected via `JedisPool` (`RedisConfig.java`: `maxTotal=50`, `maxIdle=20`, `minIdle=5`, `testOnBorrow=true`, `timeout=1000ms` in `application.properties`) for Bucket4j CAS state, `StringRedisTemplate` (`ApiKeyMetadataCache`), and `RedisLockProvider` (`SchedulingConfig`).

### 6.3 API Interfaces

| Endpoint | Method | Auth | Request Parameters / Body | Success Response | Error Responses | Source |
|---|---|---|---|---|---|---|
| `/admin/api-keys` | `POST` | Basic Auth (`ROLE_ADMIN`) | JSON `ApiKeyCreateRequest`: `ownerId` (Long, `@NotNull`), `tier` (String, `@NotBlank`), `scopes` (String[], `@NotNull`, `@Size(min=1)`) | `201 Created` `{"apiKey": "sk_live_..."}` | `400` Validation failed / unknown tier / mixed tenant tier; `401` Unauthorized | `AdminApiKeyController.java`, `GlobalExceptionHandler.java` |
| `/admin/api-keys` | `GET` | Basic Auth (`ROLE_ADMIN`) | None | `200 OK` JSON array of `ApiKeyResponse` (`id`, `ownerId`, `tier`, `scopes`, `revoked`, `createdAt`) | `401` Unauthorized | `AdminApiKeyController.java` |
| `/admin/api-keys/{id}` | `DELETE` | Basic Auth (`ROLE_ADMIN`) | Path param `id` (Long) | `204 No Content` | `404` `{"error": "API key not found", ...}`; `401` Unauthorized | `AdminApiKeyController.java`, `GlobalExceptionHandler.java` |
| `/admin/tenants/{ownerId}/tier` | `PUT` | Basic Auth (`ROLE_ADMIN`) | Path param `ownerId` (Long); JSON `TierUpdateRequest`: `tier` (String, `@NotBlank`) | `200 OK` `{"ownerId": <id>, "tier": "<tier>"}` | `400` Unknown tier; `401` Unauthorized | `AdminTenantController.java` |
| `/admin/rollup` | `POST` | Basic Auth (`ROLE_ADMIN`) | None | `200 OK` `"Rollup executed"` | `401` Unauthorized; `500` Internal server error | `RollupTriggerController.java` |
| `/admin/usage/{apiKeyId}` | `GET` | Basic Auth (`ROLE_ADMIN`) | Path param `apiKeyId` (Long) | `200 OK` JSON array of `UsageDailyRollup` | `401` Unauthorized | `UsageSummaryController.java` |
| `/v1/example-resource` | `GET` | `X-API-Key` header + `"read"` scope | Header `X-API-Key` | `200 OK` `"Success"` + `X-RateLimit-Mode`, `X-RateLimit-Limit`, `X-RateLimit-Remaining` | `401` Missing/invalid/revoked key; `403` Missing scope `read`; `429` Rate limit exceeded / Pre-auth throttled (with `Retry-After`); `503` Rate limit service unavailable (`FAIL_CLOSED`) | `DemoResourceController.java`, `ApiKeyAuthFilter.java`, `ScopeValidationFilter.java`, `RateLimitFilter.java` |

### 6.4 Communication Interfaces
- **HTTP/1.1** over TCP port `8080` (`Dockerfile`, `docker-compose.yml`). TLS/HTTPS termination is **Not Implemented** in the application.
- **RESP (Redis Serialization Protocol)** over TCP port `6379` (or `26379` via Toxiproxy).
- **PostgreSQL Wire Protocol** over TCP port `5432` (mapped to host `5433` in `docker-compose.yml`).

### 6.5 Hardware Interfaces
**Not Applicable.** Standard containerized/JVM execution environment; no specialized hardware interfaces exist.

---

## 7. Data Requirements

### 7.1 Data Models and Database Schema

| Table | Migration | Primary Key | Columns & Constraints | Indexes |
|---|---|---|---|---|
| `api_keys` | `V1__init.sql`, `V5__extend_key_prefix_length.sql` | `id` (`BIGSERIAL`) | `owner_id` (`BIGINT NOT NULL`), `key_prefix` (`VARCHAR(20) NOT NULL`), `key_hash` (`VARCHAR(64) NOT NULL`), `tier` (`VARCHAR(30) NOT NULL DEFAULT 'STARTER'`), `scopes` (`TEXT[] NOT NULL`), `revoked` (`BOOLEAN NOT NULL DEFAULT FALSE`), `created_at` (`TIMESTAMP NOT NULL DEFAULT now()`) | `UNIQUE idx_apikeys_prefix(key_prefix)`, `idx_apikeys_owner(owner_id)` |
| `rate_limit_tiers` | `V2__create_rate_limit_tiers.sql` | `tier` (`VARCHAR(30)`) | `requests_per_minute` (`INT NOT NULL`), `burst_capacity` (`INT NOT NULL`) | PK on `tier` |
| `usage_events` | `V3__create_usage_events.sql` | `id` (`BIGSERIAL`) | `api_key_id` (`BIGINT NOT NULL REFERENCES api_keys(id) ON DELETE CASCADE`), `endpoint` (`VARCHAR(255)`), `http_method` (`VARCHAR(10)`), `status_code` (`INT`), `response_time_ms` (`BIGINT`), `created_at` (`TIMESTAMP DEFAULT now()`) | `idx_usage_apikey_time(api_key_id, created_at)` |
| `usage_daily_rollup` | `V4__create_usage_daily_rollup.sql` | `id` (`BIGSERIAL`) | `api_key_id` (`BIGINT NOT NULL REFERENCES api_keys(id) ON DELETE CASCADE`), `day` (`DATE`), `request_count` (`BIGINT`), `error_count` (`BIGINT`), `avg_latency_ms` (`BIGINT`) | `UNIQUE(api_key_id, day)` |
| `tenants` | `V6__create_tenants_table.sql` | `owner_id` (`BIGINT`) | `tier` (`VARCHAR(30) NOT NULL REFERENCES rate_limit_tiers(tier)`), `updated_at` (`TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP`) | PK on `owner_id` |

### 7.2 Entity-Relationship Diagram

![Database ER Diagram](figures/fig3_er_diagram.png)

*Figure 3: PostgreSQL Entity-Relationship Diagram derived from Flyway migrations `V1`–`V6`.*

### 7.3 Data Storage, Retrieval, and Validation
- **Seeded Tiers (`V2__create_rate_limit_tiers.sql`):**
  - `STARTER`: `requests_per_minute = 60`, `burst_capacity = 10`
  - `PRO`: `requests_per_minute = 600`, `burst_capacity = 100`
  - `ENTERPRISE`: `requests_per_minute = 6000`, `burst_capacity = 1000`
- **Redis Data Structures:**
  - `apikey:meta:{prefix}`: JSON-serialized `ApiKeyMetadata` with 60-second TTL (`ApiKeyMetadataCache.java`).
  - `bucket:tenant:{ownerId}` (or `bucket:{id}`): Bucket4j CAS state with `ExpirationAfterWriteStrategy.basedOnTimeForRefillingBucketUpToMax(Duration.ofMinutes(10))` (`Bucket4jConfig.java`).
  - ShedLock key `nightlyRollupJob` via `RedisLockProvider`.
- **In-Memory Caffeine Caches:**
  - `RateLimitService.localBuckets`: `maximumSize(100_000)`, `expireAfterAccess(10m)`.
  - `PreAuthThrottleService.failureBuckets`: `maximumSize(10_000)`, `expireAfterAccess(5m)`.
- **Validation:** Jakarta Bean Validation (`@Valid`, `@NotNull`, `@NotBlank`, `@Size(min=1)`) on `ApiKeyCreateRequest` and `TierUpdateRequest` (Note: `AdminTenantController.updateTenantTier` does not have `@Valid` on `@RequestBody`, though `TierService.getTier()` validates the tier name).

### 7.4 Data Consistency, Retention, and Privacy
- **Consistency:** Authoritative tenant tier is stored in `tenants` and synchronized to `api_keys` on `updateTenantTier()`. Cache eviction on revoke/tier-update is best-effort; if Redis is down during revocation, stale cache entries can persist up to 60s (`RevocationConsistencyTest.java`).
- **Retention:** `RollupService.rollupYesterday()` deletes `usage_events` older than 30 days (`LocalDateTime.now().minusDays(30)`). Rolled-up `usage_daily_rollup` rows have no automatic deletion policy.
- **Privacy:** Raw API keys are never persisted; only `key_prefix` (20 chars) and `key_hash` (SHA-256 hex) are stored. `ApiKeyResponse` omits `keyHash`.

---

## 8. Rate Limiting Mechanism

### 8.1 Rate Limiting Approach and Implemented Algorithm
The system implements **only one rate-limiting algorithm**: the **Token Bucket** algorithm using **Bucket4j 8.19.0** (`RateLimitService.java`, `PreAuthThrottleService.java`). Fixed Window, Sliding Window, and Leaky Bucket algorithms are **Not Implemented**.

### 8.2 Algorithm Working Principle
Each tenant bucket is configured in `RateLimitService.buildConfig(RateLimitTier)` (`RateLimitService.java:127-133`):
```java
BucketConfiguration.builder()
    .addLimit(limit -> limit
        .capacity(tier.getBurstCapacity())
        .refillGreedy(tier.getRequestsPerMinute(), Duration.ofMinutes(1)))
    .build();
```
- **Capacity (`burst_capacity`):** Maximum tokens a bucket can hold (e.g., 10 for `STARTER`, 100 for `PRO`, 1000 for `ENTERPRISE`).
- **Greedy Refill (`refillGreedy`):** Replenishes `requests_per_minute` tokens smoothly over 1 minute (e.g., for `STARTER` at 60/min, 1 token every 1 second; for `PRO` at 600/min, 10 tokens every 1 second).
- **Pre-Auth Secondary Limiter (`PreAuthThrottleService.java`):** Also uses a Bucket4j Token Bucket with `capacity(burstCapacity)` (default `15`) and `refillGreedy(failuresPerMinute, Duration.ofMinutes(1))` (default `30/min`), stored in a per-JVM Caffeine cache keyed by resolved client IP.

### 8.3 Request Evaluation Process
Pseudocode derived directly from `RateLimitFilter.doFilterInternal()` and `RateLimitService.evaluate()`:
```text
IF request.attribute("API_KEY") == null:
    pass filterChain (bypass rate limiting)
    RETURN

tier = TierService.getTier(apiKey.tier)   // PostgreSQL lookup
IF !gateway.ratelimit.enabled:
    RETURN RateLimitResult(allowed=true, mode="DISABLED", limit=tier.requestsPerMinute)

bucketKey = (apiKey.ownerId != null) ? "bucket:tenant:" + apiKey.ownerId : "bucket:" + apiKey.id
TRY:
    bucket = proxyManager.getProxy(bucketKey, buildConfig(tier))   // Redis CAS
    probe = bucket.tryConsumeAndReturnRemaining(1)
    IF probe.isConsumed():
        RETURN allowed=true, remaining=probe.remainingTokens, mode="REDIS"
    ELSE:
        retryAfter = max(1, probe.nanosToWaitForRefill / 1_000_000_000)
        RETURN allowed=false, remaining=0, retryAfter=retryAfter, mode="REDIS"
CATCH Exception ex:
    SWITCH gateway.ratelimit.fallback-mode:
        CASE FAIL_CLOSED:    RETURN allowed=false, serviceUnavailable=true, retryAfter=1, mode="FAIL_CLOSED"
        CASE FAIL_OPEN:      RETURN allowed=true, remaining=limit, mode="FAIL_OPEN"
        CASE LOCAL_FALLBACK: evaluate localBuckets.get(bucketKey) in Caffeine, mode="LOCAL_FALLBACK"
```

### 8.4 Request Acceptance, Rejection, and HTTP Headers
- **Headers always set by `RateLimitFilter`:** `X-RateLimit-Mode`, `X-RateLimit-Limit`.
- **Accepted (`allowed == true`):** Sets `X-RateLimit-Remaining: <remaining>` and forwards to `DemoResourceController` (`200 OK`).
- **Rejected — Quota Exhausted (`allowed == false, serviceUnavailable == false`):** Sets `Retry-After` and `X-RateLimit-Remaining: 0`, returns `429 Too Many Requests` `{"error": "Rate limit exceeded"}`.
- **Rejected — Redis Unavailable (`serviceUnavailable == true`, `FAIL_CLOSED`):** Sets `Retry-After: 1` and `X-RateLimit-Remaining: 0`, returns `503 Service Unavailable` `{"error": "Rate limit service unavailable"}`.

### 8.5 Time Window and Refill Management
Bucket4j's `refillGreedy` continuously calculates token replenishment based on elapsed nanoseconds since the last refill timestamp stored in the bucket state. In `RateLimitService.fromProbe()`, `Retry-After` uses integer floor division `Math.max(1, nanos / 1_000_000_000)`, whereas `PreAuthThrottleService.nanosToCeilingSeconds()` uses ceiling division `Math.max(1L, (nanos + 999_999_999L) / 1_000_000_000L)`.

### 8.6 Client and Tenant Identification
- **Authenticated Rate Limiting:** Keyed by `bucket:tenant:{ownerId}` (`RateLimitService.java:52-56`), so all API keys belonging to the same tenant share a single quota. Falls back to `bucket:{apiKeyId}` if `ownerId` is null.
- **Pre-Auth Throttling:** Keyed by resolved client IP (`PreAuthThrottleService.resolveClientIp()`).

### 8.7 State Management and Resilience Fallback Modes

| Mode (`RateLimitFallbackMode`) | Behavior on Redis Exception | HTTP Status on Exhaustion/Failure | Header `X-RateLimit-Mode` |
|---|---|---|---|
| `FAIL_CLOSED` (default) | Rejects request immediately | `503 Service Unavailable` | `FAIL_CLOSED` |
| `FAIL_OPEN` | Allows request without consuming tokens | `200 OK` (from controller) | `FAIL_OPEN` |
| `LOCAL_FALLBACK` | Evaluates per-JVM Caffeine Token Bucket (`100,000` max entries, 10m idle expiry) | `200 OK` or `429 Too Many Requests` | `LOCAL_FALLBACK` |

### 8.8 Concurrency Handling and Distributed Processing
- **Distributed Atomicity:** `Bucket4jConfig` uses `Bucket4jJedis.casBasedBuilder(jedisPool)`, which uses Redis Compare-And-Swap (CAS) atomic updates so concurrent requests across multiple gateway instances cannot overspend tokens.
- **Connection Pooling:** `JedisPool` is configured with `maxTotal=50`, `maxIdle=20`, `minIdle=5`, `testOnBorrow=true`.
- **Distributed Scheduler Lock:** `RollupScheduler` uses ShedLock (`RedisLockProvider`) to ensure only one instance runs the 02:00 AM rollup job.

### 8.9 Algorithmic Limitations and Implementation Trade-offs
1. **Local Fallback Multi-Instance Drift:** Under `LOCAL_FALLBACK`, each JVM maintains an independent Caffeine cache, multiplying effective burst/rate limits by the number of running gateway instances.
2. **Pre-Auth Throttle Per-JVM Scope:** `PreAuthThrottleService` uses a local Caffeine cache (`10,000` max IPs), so distributed attackers hitting multiple gateway instances behind a load balancer get separate failure budgets per instance.
3. **Uncached Tier Lookup:** `TierService.getTier()` executes a PostgreSQL `findById` query on every `RateLimitService.evaluate()` call.
4. **Static Burst/Rate Coupling:** `BucketConfiguration` is only created when a bucket key is first initialized in Redis (`proxyManager.getProxy(bucketKey, () -> config)`), requiring explicit `invalidateTenantBucket(ownerId)` on tier changes.

---

## 9. System Constraints and Limitations

### Confirmed Technical Limitations
1. **Single Hardcoded Demo Endpoint:** Only `GET /v1/example-resource` exists as a protected resource; there is no dynamic proxy routing (`DemoResourceController.java`).
2. **Hardcoded Scope Check:** `ScopeValidationFilter` only checks `/v1/` paths for the `"read"` scope (`ScopeValidationFilter.java:23,31`).
3. **No Tier Management API:** `rate_limit_tiers` are seeded via `V2__create_rate_limit_tiers.sql`; no `/admin/tiers` endpoints exist.
4. **Missing `@Valid` on `TierUpdateRequest`:** `AdminTenantController.updateTenantTier()` omits `@Valid` on `@RequestBody TierUpdateRequest` (though `TierService.getTier()` still rejects unknown/blank tiers).
5. **No Logging of Filter-Rejected Requests:** `UsageLoggerService` is only invoked inside `DemoResourceController` (`200 OK`); `401`, `403`, `429`, and `503` responses are not recorded in `usage_events`.
6. **Static Admin Credentials:** Single `admin:admin` Basic Auth user configured in `application.properties`.
7. **Cache-Aside Revocation Race Condition:** Documented in `RevocationConsistencyTest.java` — if Redis is unavailable during `revoke()`, or a concurrent `verify()` reads before `revoke()` commits and writes after `evict()`, stale metadata can remain in Redis for up to 60 seconds.

### Known Algorithmic Limitations
- Only Token Bucket (`refillGreedy`) is implemented; strict Sliding Window or Leaky Bucket smoothing is unavailable.
- `LOCAL_FALLBACK` and `PreAuthThrottleService` do not synchronize state across multiple JVM instances.

### Infrastructure & Dependency Limitations
- Requires PostgreSQL 16 (uses PostgreSQL-specific `TEXT[]` and `ON CONFLICT` SQL) and Redis 7 (with `lettuce-core` excluded in favor of `jedis`).
- `JedisPool` max connections is hardcoded to `50` in `RedisConfig.java:24`.

### Unverified Potential Limitations
- Behavior under sustained high-concurrency Redis/PostgreSQL saturation was not benchmarked in this SRS verification session.

---

## 10. System Validation and Acceptance Criteria

| Criterion ID | Acceptance Criterion | Verification Method | Status |
|---|---|---|---|
| **AC-01** | Missing/invalid `X-API-Key` returns `401`, missing `"read"` scope returns `403`, valid key returns `200` within burst and `429` with `Retry-After` after burst exhaustion. | `AuthFlowIntegrationTest`, `FullAuthFlowIntegrationTest` | **Implemented in Test Suite (Not Executed in Session)** |
| **AC-02** | Multiple keys under the same `ownerId` share one quota; separate `ownerId` tenants remain isolated; tier upgrades/downgrades take effect immediately. | `TenantQuotaIsolationIntegrationTest` | **Implemented in Test Suite (Not Executed in Session)** |
| **AC-03** | Pre-auth IP throttling returns `429` with `Retry-After` and zero DB queries after failure burst, while cached valid tenants on the same IP still receive `200`. | `PreAuthThrottleUnitTest` (Passed), `PreAuthThrottleIntegrationTest` (Not Executed) | **Partially Verified (Unit Passed)** |
| **AC-04** | `RateLimitService` handles `FAIL_CLOSED` (503), `FAIL_OPEN`, `LOCAL_FALLBACK`, and `DISABLED` modes accurately. | `RateLimitServiceTest` | **Verified (7/7 Passed in Session)** |
| **AC-05** | `HashUtil` produces consistent lowercase 64-char SHA-256 hex digests and verifies keys in constant time via `MessageDigest.isEqual()`. | `HashUtilTest`, `TimingAttackTest` | **Verified (8/8 Passed in Session)** |
| **AC-06** | `UsageLoggerService` persists events and suppresses DB exceptions without breaking the caller. | `UsageLoggerServiceTest` | **Verified (2/2 Passed in Session)** |
| **AC-07** | Nightly rollup (`RollupScheduler`, `RollupService`) and `UsageSummaryController` accuracy. | None implemented | **TBD — No Automated Tests Found** |

---

## 11. Testing Requirements

### 11.1 Unit Tests (Executed in This Session)
Command executed: `.\mvnw.cmd test "-Dtest=RateLimitServiceTest,PreAuthThrottleUnitTest,HashUtilTest,UsageLoggerServiceTest,TimingAttackTest"`  
Result: **BUILD SUCCESS — Tests run: 20, Failures: 0, Errors: 0, Skipped: 0**.

| Test Class | Tests Run | Passed | Scope Verified |
|---|---|---|---|
| `RateLimitServiceTest` | 7 | 7 | Tenant vs key bucket resolution, rejected probe propagation, `FAIL_CLOSED`, `FAIL_OPEN`, `LOCAL_FALLBACK`, `DISABLED` |
| `PreAuthThrottleUnitTest` | 3 | 3 | Spoofed XFF ignored, trusted-proxy XFF extraction, `Retry-After` ceiling calculation |
| `HashUtilTest` | 6 | 6 | SHA-256 determinism, uniqueness, match/mismatch, empty string, lowercase hex format |
| `TimingAttackTest` | 2 | 2 | Constant-time `MessageDigest.isEqual()` latency independence, `HashUtil` mismatch correctness |
| `UsageLoggerServiceTest` | 2 | 2 | Event persistence, DB exception suppression |

### 11.2 Integration Tests (Implemented in `src/test/java`, Not Executed in Session)
All integration tests extend `BaseIntegrationTest` using Testcontainers (`postgres:16-alpine`, `redis:7-alpine`):
- `ApiGatewayApplicationTests` (`contextLoads`)
- `AdminCrudIntegrationTest` (2 tests: CRUD + Basic Auth enforcement)
- `ApiKeyCacheIntegrationTest` (2 tests: revocation eviction + 20-char prefix lookup)
- `LegacyApiKeyMigrationIntegrationTest` (4 tests: lazy 12->20 char upgrade, wrong secret, revoked key, concurrent migration)
- `RevocationConsistencyTest` (3 tests: Redis-up eviction, Redis-down stale cache, concurrent read/revoke race)
- `AuthFlowIntegrationTest` (4 tests: 401, 401, 403, 200)
- `FullAuthFlowIntegrationTest` (1 test: end-to-end burst + 429)
- `PreAuthThrottleIntegrationTest` (1 test: shared NAT IP preservation + zero DB queries when throttled)
- `TenantQuotaIsolationIntegrationTest` (2 tests: multi-key shared quota, tenant isolation, tier upgrade/downgrade)

### 11.3 Load & Fault-Injection Tests (Scripts Present, Not Executed in Session)
Located in `load-tests/` (k6 JavaScript scripts): `rate-limit-breach.js`, `tenant-isolation.js`, `rq1-fault-injection.js`, `rq2b-scale-test.js`, `rq2b-real-tmp.js`. Also `TimingBenchmarkMain.java` exists in `src/test/java/com/gateway/timing/`.

### 11.4 Recommended Future Tests
- Unit/integration tests for `RollupService`, `RollupScheduler`, `RollupTriggerController`, and `UsageSummaryController`.
- Integration test for `UsageLoggerService` `CallerRunsPolicy` backpressure when `usageLogExecutor` queue (500) saturates.

---

## 12. Future Enhancements

All items below are **Proposed – Not Currently Implemented**:
1. **[Proposed – Not Currently Implemented]** Cache `RateLimitTier` entities in Caffeine or Redis to eliminate per-request PostgreSQL lookups in `TierService.getTier()`.
2. **[Proposed – Not Currently Implemented]** Support dynamic upstream reverse-proxy routing and configurable per-route scope requirements beyond `/v1/example-resource` and `"read"`.
3. **[Proposed – Not Currently Implemented]** Add `/admin/tiers` CRUD endpoints to manage rate-limit tiers without database migrations.
4. **[Proposed – Not Currently Implemented]** Log rejected requests (`401`, `403`, `429`, `503`) to `usage_events` or a dedicated security/audit log for complete observability.
5. **[Proposed – Not Currently Implemented]** Add `@Valid` to `AdminTenantController.updateTenantTier()` and expose `keyPrefix` in `ApiKeyResponse`.
6. **[Proposed – Not Currently Implemented]** Externalize `PreAuthThrottleService` failure buckets to Redis when running multiple gateway instances.

---

## 13. Appendices

### Appendix A: Glossary
- **Bucket4j:** Java rate-limiting library implementing the Token Bucket algorithm with distributed Redis CAS support.
- **ShedLock:** Distributed lock library ensuring scheduled tasks execute at most once at a time across nodes.
- **Tenant:** An API consumer organization identified by `owner_id` in `tenants` and `api_keys`, sharing a single rate-limit quota.
- **Toxiproxy:** TCP proxy used in `docker-compose.yml` to simulate Redis latency and outages.

### Appendix B: API Reference
See **Section 6.3 API Interfaces (Table 10)** for the complete endpoint specification.

### Appendix C: Requirement Traceability Matrix

| Requirement ID | Requirement Description | Module | Source File | Related Test Case | Implementation Status |
|---|---|---|---|---|---|
| FR-001 | API Key Extraction & Format Validation | Auth | `ApiKeyAuthFilter.java` | `AuthFlowIntegrationTest.shouldReturn401WhenNoApiKeyProvided` | Implemented (Test not run in session) |
| FR-002 | Cache-First API Key Verification | Auth | `ApiKeyAuthFilter.java`, `ApiKeyService.java` | `PreAuthThrottleIntegrationTest.cachedValidTenants...` | Implemented (Test not run in session) |
| FR-003 | Pre-Authentication IP Failure Throttling | Auth | `PreAuthThrottleService.java` | `PreAuthThrottleUnitTest` (3/3 passed) | Tested |
| FR-004 | DB Key Verification & Lazy Legacy Migration | Auth / Key | `ApiKeyService.java`, `HashUtil.java` | `HashUtilTest` (6/6), `TimingAttackTest` (2/2), `LegacyApiKeyMigrationIntegrationTest` (not run) | Tested (Unit) / Implemented (Integration) |
| FR-005 | Endpoint Scope Authorization | Auth | `ScopeValidationFilter.java` | `AuthFlowIntegrationTest.shouldReturn403WhenKeyLacksRequiredScope` | Implemented (Test not run in session) |
| FR-006 | Admin HTTP Basic Authentication | Auth | `SecurityConfig.java` | `AdminCrudIntegrationTest.adminUnreachableWithoutBasicAuth` | Implemented (Test not run in session) |
| FR-007 | Create API Key | API Key | `AdminApiKeyController.java`, `ApiKeyService.java` | `AdminCrudIntegrationTest.adminCrud_create_list_revoke` | Implemented (Test not run in session) |
| FR-008 | List API Keys | API Key | `AdminApiKeyController.java`, `ApiKeyService.java` | `AdminCrudIntegrationTest.adminCrud_create_list_revoke` | Implemented (Test not run in session) |
| FR-009 | Revoke API Key & Evict Cache | API Key | `AdminApiKeyController.java`, `ApiKeyService.java` | `ApiKeyCacheIntegrationTest`, `RevocationConsistencyTest` | Implemented (Test not run in session) |
| FR-010 | Update Tenant Tier & Invalidate Bucket | Tenant | `AdminTenantController.java`, `ApiKeyService.java`, `RateLimitService.java` | `TenantQuotaIsolationIntegrationTest` | Implemented (Test not run in session) |
| FR-011 | Distributed Token-Bucket Rate Evaluation | Rate Limit | `RateLimitService.java`, `Bucket4jConfig.java` | `RateLimitServiceTest` (7/7 passed) | Tested |
| FR-012 | Rate-Limit Response Headers | Rate Limit | `RateLimitFilter.java` | `FullAuthFlowIntegrationTest.fullFlow_auth_scope_ratelimit` | Implemented (Test not run in session) |
| FR-013 | Redis Failure Fallback Handling | Rate Limit | `RateLimitService.java`, `RateLimitFallbackMode.java` | `RateLimitServiceTest` (`evaluate_failClosed/Open/localFallback`) | Tested |
| FR-014 | Rate-Limit Feature Toggle | Rate Limit | `RateLimitService.java` | `RateLimitServiceTest.evaluate_disabled_allowsWithoutCallingRedis` | Tested |
| FR-015 | Asynchronous Usage Event Logging | Usage | `UsageLoggerService.java`, `AsyncConfig.java` | `UsageLoggerServiceTest` (2/2 passed) | Tested |
| FR-016 | Nightly Usage Rollup & 30-Day Cleanup | Usage | `RollupScheduler.java`, `RollupService.java`, `RollupTriggerController.java` | No test identified | Implemented |
| FR-017 | Query Daily Usage Summary | Usage | `UsageSummaryController.java`, `UsageRollupRepository.java` | No test identified | Implemented |
| FR-018 | Protected Demo Endpoint | Demo | `DemoResourceController.java` | `AuthFlowIntegrationTest`, `FullAuthFlowIntegrationTest` | Implemented (Test not run in session) |

### Appendix D: Assumptions and Open Questions
1. **Author / Institution Metadata:** Author name, institution, department, and academic year are not present in the repository and are marked as placeholders.
2. **Integration & Load Test Execution:** Testcontainers integration tests and k6 load scripts exist in the repository but were not executed during this session; therefore, their runtime pass/fail results for the current workspace state are unverified here.
3. **Production Deployment Topology:** Multi-instance deployment is supported by Redis-backed Bucket4j and ShedLock, but `application.properties` contains local development defaults (`localhost`, `admin:admin`).

### Appendix E: Technical References
- ISO/IEC/IEEE 29148:2018 — Systems and software engineering — Life cycle processes — Requirements engineering.
- Bucket4j 8.19.0 Documentation (Jedis CAS ProxyManager & `refillGreedy`).
- Spring Boot 4.1.0 & Spring Security Reference Documentation.
- Flyway & PostgreSQL 16 Documentation.
- ShedLock 5.10.0 (`RedisLockProvider`) Documentation.
