package com.gateway.ratelimit.service;

import com.gateway.apikey.entity.ApiKey;
import com.gateway.ratelimit.entity.RateLimitTier;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.github.bucket4j.Bucket;
import io.github.bucket4j.BucketConfiguration;
import io.github.bucket4j.ConsumptionProbe;
import io.github.bucket4j.redis.jedis.cas.JedisBasedProxyManager;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.time.Duration;

@Slf4j
@Service
public class RateLimitService {

    private final JedisBasedProxyManager<String> proxyManager;
    private final TierService tierService;
    private final RateLimitFallbackMode fallbackMode;
    private final boolean rateLimitEnabled;

    private final Cache<String, Bucket> localBuckets = Caffeine.newBuilder()
            .expireAfterAccess(Duration.ofMinutes(10))
            .maximumSize(100_000)
            .build();

    @Autowired
    public RateLimitService(
            JedisBasedProxyManager<String> proxyManager,
            TierService tierService,
            @Value("${gateway.ratelimit.fallback-mode:FAIL_CLOSED}") RateLimitFallbackMode fallbackMode,
            @Value("${gateway.ratelimit.enabled:true}") boolean rateLimitEnabled) {
        this.proxyManager = proxyManager;
        this.tierService = tierService;
        this.fallbackMode = fallbackMode;
        this.rateLimitEnabled = rateLimitEnabled;
    }

    public RateLimitService(JedisBasedProxyManager<String> proxyManager, TierService tierService, RateLimitFallbackMode fallbackMode) {
        this(proxyManager, tierService, fallbackMode, true);
    }

    public RateLimitService(JedisBasedProxyManager<String> proxyManager, TierService tierService) {
        this(proxyManager, tierService, RateLimitFallbackMode.FAIL_CLOSED, true);
    }

    private static String resolveBucketKey(ApiKey apiKey) {
        return apiKey.getOwnerId() != null
                ? "bucket:tenant:" + apiKey.getOwnerId()
                : "bucket:" + apiKey.getId();
    }

    /**
     * Removes any cached Redis or local Caffeine bucket for the given tenant so
     * subsequent requests re-initialize with the tenant's updated tier.
     */
    public void invalidateTenantBucket(Long ownerId) {
        if (ownerId == null) {
            return;
        }
        String bucketKey = "bucket:tenant:" + ownerId;
        localBuckets.invalidate(bucketKey);
        try {
            proxyManager.removeProxy(bucketKey);
        } catch (Exception ex) {
            log.warn("Failed to remove Redis bucket for tenant {}: {}", ownerId, ex.getMessage());
        }
    }

    public ConsumptionProbe tryConsume(ApiKey apiKey) {
        RateLimitTier tier = tierService.getTier(apiKey.getTier());
        BucketConfiguration config = buildConfig(tier);
        String bucketKey = resolveBucketKey(apiKey);
        Bucket bucket = proxyManager.getProxy(bucketKey, () -> config);
        return bucket.tryConsumeAndReturnRemaining(1);
    }

    public RateLimitResult evaluate(ApiKey apiKey) {
        RateLimitTier tier = tierService.getTier(apiKey.getTier());
        long limit = tier.getRequestsPerMinute();
        if (!rateLimitEnabled) {
            return new RateLimitResult(true, false, limit, limit, 0, "DISABLED");
        }
        String bucketKey = resolveBucketKey(apiKey);

        try {
            BucketConfiguration config = buildConfig(tier);
            Bucket bucket = proxyManager.getProxy(bucketKey, () -> config);
            ConsumptionProbe probe = bucket.tryConsumeAndReturnRemaining(1);
            return fromProbe(probe, limit, "REDIS");
        } catch (Exception ex) {
            log.warn("Redis rate-limit evaluation failed for key {}: {} (fallback={})",
                    apiKey.getId(), ex.getMessage(), fallbackMode);
            return handleFallback(bucketKey, tier, limit);
        }
    }

    private RateLimitResult handleFallback(String bucketKey, RateLimitTier tier, long limit) {
        return switch (fallbackMode) {
            case FAIL_CLOSED -> new RateLimitResult(false, true, limit, 0, 1, "FAIL_CLOSED");
            case FAIL_OPEN -> new RateLimitResult(true, false, limit, limit, 0, "FAIL_OPEN");
            case LOCAL_FALLBACK -> {
                Bucket localBucket = localBuckets.get(bucketKey, k -> Bucket.builder()
                        .addLimit(l -> l
                                .capacity(tier.getBurstCapacity())
                                .refillGreedy(tier.getRequestsPerMinute(), Duration.ofMinutes(1)))
                        .build());
                ConsumptionProbe probe = localBucket.tryConsumeAndReturnRemaining(1);
                yield fromProbe(probe, limit, "LOCAL_FALLBACK");
            }
        };
    }

    private static RateLimitResult fromProbe(ConsumptionProbe probe, long limit, String mode) {
        if (probe.isConsumed()) {
            return new RateLimitResult(true, false, limit, probe.getRemainingTokens(), 0, mode);
        }
        long retryAfter = Math.max(1, probe.getNanosToWaitForRefill() / 1_000_000_000);
        return new RateLimitResult(false, false, limit, 0, retryAfter, mode);
    }

    private static BucketConfiguration buildConfig(RateLimitTier tier) {
        return BucketConfiguration.builder()
                .addLimit(limit -> limit
                        .capacity(tier.getBurstCapacity())
                        .refillGreedy(tier.getRequestsPerMinute(), Duration.ofMinutes(1)))
                .build();
    }
}
