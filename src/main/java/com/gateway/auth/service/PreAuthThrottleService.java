package com.gateway.auth.service;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.github.bucket4j.Bucket;
import io.github.bucket4j.ConsumptionProbe;
import io.github.bucket4j.EstimationProbe;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.List;
import java.util.Set;

/**
 * Bounded per-source-IP failure-rate limiter that throttles repeated invalid API-key
 * attempts before database lookups, without locking out already-cached valid tenants
 * sharing a NAT or reverse-proxy address.
 */
@Service
public class PreAuthThrottleService {

    private final boolean enabled;
    private final int burstCapacity;
    private final int failuresPerMinute;
    private final boolean trustForwardedFor;
    private final Set<String> trustedProxies;
    private final Cache<String, Bucket> failureBuckets;

    @Autowired
    public PreAuthThrottleService(
            @Value("${gateway.auth.pre-auth-throttle.enabled:true}") boolean enabled,
            @Value("${gateway.auth.pre-auth-throttle.burst:15}") int burstCapacity,
            @Value("${gateway.auth.pre-auth-throttle.failures-per-minute:30}") int failuresPerMinute,
            @Value("${gateway.auth.trust-forwarded-for:false}") boolean trustForwardedFor,
            @Value("${gateway.auth.trusted-proxies:}") List<String> trustedProxies) {
        this.enabled = enabled;
        this.burstCapacity = burstCapacity;
        this.failuresPerMinute = failuresPerMinute;
        this.trustForwardedFor = trustForwardedFor;
        this.trustedProxies = trustedProxies == null ? Set.of() : Set.copyOf(trustedProxies);
        this.failureBuckets = Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterAccess(Duration.ofMinutes(5))
                .build();
    }

    public PreAuthThrottleService(boolean enabled, int burstCapacity, int failuresPerMinute) {
        this(enabled, burstCapacity, failuresPerMinute, false, List.of());
    }

    /**
     * Resolves client IP securely: ignores X-Forwarded-For unless explicitly enabled
     * and the immediate peer is in the configured trusted-proxies list.
     */
    public String resolveClientIp(HttpServletRequest request) {
        String remoteAddr = request.getRemoteAddr();
        if (!trustForwardedFor || remoteAddr == null || !trustedProxies.contains(remoteAddr)) {
            return remoteAddr;
        }
        String xff = request.getHeader("X-Forwarded-For");
        if (xff == null || xff.isBlank()) {
            return remoteAddr;
        }
        String[] parts = xff.split(",");
        for (int i = parts.length - 1; i >= 0; i--) {
            String candidate = parts[i].trim();
            if (!candidate.isEmpty() && !trustedProxies.contains(candidate)) {
                return candidate;
            }
        }
        return remoteAddr;
    }

    /**
     * Returns true if the source IP has exhausted its invalid-attempt allowance.
     */
    public boolean isThrottled(String clientIp) {
        if (!enabled || clientIp == null || clientIp.isBlank()) {
            return false;
        }
        Bucket bucket = failureBuckets.getIfPresent(clientIp);
        return bucket != null && bucket.getAvailableTokens() <= 0;
    }

    /**
     * Computes Retry-After in whole seconds (ceiling) from the bucket's refill state.
     */
    public long getRetryAfterSeconds(String clientIp) {
        if (!enabled || clientIp == null || clientIp.isBlank()) {
            return 1L;
        }
        Bucket bucket = failureBuckets.getIfPresent(clientIp);
        if (bucket == null) {
            return 1L;
        }
        EstimationProbe probe = bucket.estimateAbilityToConsume(1);
        if (probe.canBeConsumed()) {
            return 1L;
        }
        return nanosToCeilingSeconds(probe.getNanosToWaitForRefill());
    }

    /**
     * Records a failed authentication attempt for the source IP.
     * Returns seconds to wait if the failure budget is now exhausted, or 0 otherwise.
     */
    public long recordFailure(String clientIp) {
        if (!enabled || clientIp == null || clientIp.isBlank()) {
            return 0;
        }
        Bucket bucket = failureBuckets.get(clientIp, ip -> Bucket.builder()
                .addLimit(l -> l
                        .capacity(burstCapacity)
                        .refillGreedy(failuresPerMinute, Duration.ofMinutes(1)))
                .build());
        ConsumptionProbe probe = bucket.tryConsumeAndReturnRemaining(1);
        if (probe.isConsumed()) {
            return 0;
        }
        return nanosToCeilingSeconds(probe.getNanosToWaitForRefill());
    }

    private static long nanosToCeilingSeconds(long nanos) {
        if (nanos <= 0) {
            return 1L;
        }
        return Math.max(1L, (nanos + 999_999_999L) / 1_000_000_000L);
    }
}
