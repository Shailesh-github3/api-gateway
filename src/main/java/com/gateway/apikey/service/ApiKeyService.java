package com.gateway.apikey.service;

import com.gateway.apikey.dto.ApiKeyMetadata;
import com.gateway.apikey.dto.ApiKeyResponse;
import com.gateway.apikey.entity.ApiKey;
import com.gateway.apikey.entity.Tenant;
import com.gateway.apikey.repository.ApiKeyRepository;
import com.gateway.apikey.repository.TenantRepository;
import com.gateway.common.util.HashUtil;
import com.gateway.common.util.KeyGenerator;
import com.gateway.ratelimit.service.RateLimitService;
import com.gateway.ratelimit.service.TierService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.List;
import java.util.Optional;

@Slf4j
@Service
public class ApiKeyService {

    public static final int KEY_PREFIX_LENGTH = 20; // "sk_live_" (8) + 12 Base64URL chars (72 bits)
    public static final int LEGACY_KEY_PREFIX_LENGTH = 12;

    public enum CacheAuthStatus { HIT_VALID, HIT_INVALID, MISS }

    public record CacheAuthResult(CacheAuthStatus status, ApiKey apiKey) {}

    private final ApiKeyRepository apiKeyRepository;
    private final KeyGenerator keyGenerator;
    private final ApiKeyMetadataCache metadataCache;
    private final HashUtil hashUtil;
    private final PlatformTransactionManager transactionManager;
    private final TenantRepository tenantRepository;
    private final TierService tierService;
    private final RateLimitService rateLimitService;

    @Autowired
    public ApiKeyService(ApiKeyRepository apiKeyRepository,
                         KeyGenerator keyGenerator,
                         ApiKeyMetadataCache metadataCache,
                         HashUtil hashUtil,
                         PlatformTransactionManager transactionManager,
                         TenantRepository tenantRepository,
                         TierService tierService,
                         RateLimitService rateLimitService) {
        this.apiKeyRepository = apiKeyRepository;
        this.keyGenerator = keyGenerator;
        this.metadataCache = metadataCache;
        this.hashUtil = hashUtil;
        this.transactionManager = transactionManager;
        this.tenantRepository = tenantRepository;
        this.tierService = tierService;
        this.rateLimitService = rateLimitService;
    }

    public ApiKeyService(ApiKeyRepository apiKeyRepository,
                         KeyGenerator keyGenerator,
                         ApiKeyMetadataCache metadataCache,
                         HashUtil hashUtil,
                         PlatformTransactionManager transactionManager) {
        this(apiKeyRepository, keyGenerator, metadataCache, hashUtil, transactionManager, null, null, null);
    }

    /**
     * Generates a new API key, stores the prefix and hash, and returns the raw key.
     * Enforces one authoritative subscription tier per tenant (ownerId).
     */
    @Transactional
    public String generateAndStore(Long ownerId, String tier, String[] scopes) {
        if (tierService != null) {
            tierService.getTier(tier); // Reject invalid tier names
        }
        if (tenantRepository != null) {
            Tenant existing = tenantRepository.findById(ownerId).orElse(null);
            if (existing == null) {
                tenantRepository.save(new Tenant(ownerId, tier));
            } else if (!existing.getTier().equals(tier)) {
                throw new IllegalArgumentException(
                        "Tenant " + ownerId + " is bound to tier " + existing.getTier()
                                + "; cannot create key with tier " + tier);
            }
        }

        String rawKey = keyGenerator.generate();
        String prefix = rawKey.substring(0, KEY_PREFIX_LENGTH); // "sk_live_" (8) + 12 chars = 72 bits
        String hash = hashUtil.hash(rawKey);

        ApiKey apiKey = new ApiKey();
        apiKey.setOwnerId(ownerId);
        apiKey.setKeyPrefix(prefix);
        apiKey.setKeyHash(hash);
        apiKey.setTier(tier);
        apiKey.setScopes(scopes);

        apiKeyRepository.save(apiKey);
        return rawKey;
    }

    /**
     * Checks only the trusted Redis metadata cache (zero PostgreSQL queries).
     * Used before pre-authentication IP throttling so already-cached valid tenants
     * are not locked out if another client behind the same NAT/proxy exhausts the IP budget.
     */
    public CacheAuthResult verifyFromCacheOnly(String rawKey) {
        if (rawKey == null || rawKey.length() < KEY_PREFIX_LENGTH) {
            return new CacheAuthResult(CacheAuthStatus.MISS, null);
        }
        String prefix = rawKey.substring(0, KEY_PREFIX_LENGTH);
        Optional<ApiKeyMetadata> cachedMetadata = metadataCache.get(prefix);
        if (cachedMetadata.isEmpty() || cachedMetadata.get().getOwnerId() == null) {
            return new CacheAuthResult(CacheAuthStatus.MISS, null);
        }
        ApiKeyMetadata metadata = cachedMetadata.get();
        if (metadata.isRevoked() || !hashUtil.verify(rawKey, metadata.getKeyHash())) {
            return new CacheAuthResult(CacheAuthStatus.HIT_INVALID, null);
        }
        return new CacheAuthResult(CacheAuthStatus.HIT_VALID, reconstructFromMetadata(prefix, metadata));
    }

    private static ApiKey reconstructFromMetadata(String prefix, ApiKeyMetadata metadata) {
        ApiKey apiKey = new ApiKey();
        apiKey.setId(metadata.getId());
        apiKey.setOwnerId(metadata.getOwnerId());
        apiKey.setKeyPrefix(prefix);
        apiKey.setKeyHash(metadata.getKeyHash());
        apiKey.setTier(metadata.getTier());
        apiKey.setScopes(metadata.getScopes());
        apiKey.setRevoked(metadata.isRevoked());
        return apiKey;
    }

    /**
     * Updates a tenant's authoritative tier, syncs all keys owned by that tenant,
     * evicts cached key metadata, and invalidates the tenant's rate-limit bucket.
     */
    @Transactional
    public void updateTenantTier(Long ownerId, String newTier) {
        if (tierService != null) {
            tierService.getTier(newTier); // Validate tier exists
        }
        if (tenantRepository != null) {
            Tenant tenant = tenantRepository.findById(ownerId).orElse(new Tenant(ownerId, newTier));
            tenant.setTier(newTier);
            tenantRepository.save(tenant);
        }
        apiKeyRepository.updateTierByOwnerId(ownerId, newTier);
        for (ApiKey key : apiKeyRepository.findAllByOwnerId(ownerId)) {
            metadataCache.evict(key.getKeyPrefix());
        }
        if (rateLimitService != null) {
            rateLimitService.invalidateTenantBucket(ownerId);
        }
    }

    /**
     * Verifies an incoming raw key against cache/database, with backward-compatible
     * lazy migration for legacy 12-character prefixes.
     */
    public Optional<ApiKey> verify(String rawKey) {
        if (rawKey == null || rawKey.length() < KEY_PREFIX_LENGTH) {
            return Optional.empty();
        }

        String prefix = rawKey.substring(0, KEY_PREFIX_LENGTH);

        // 1. Check cache first
        Optional<ApiKeyMetadata> cachedMetadata = metadataCache.get(prefix);

        if (cachedMetadata.isPresent() && cachedMetadata.get().getOwnerId() != null) {
            ApiKeyMetadata metadata = cachedMetadata.get();

            if (metadata.isRevoked()) {
                return Optional.empty();
            }

            // Verify hash against cached value (no DB query)
            boolean isValid = hashUtil.verify(rawKey, metadata.getKeyHash());
            if (!isValid) {
                return Optional.empty();
            }

            // Reconstruct ApiKey entity from cached metadata
            ApiKey apiKey = new ApiKey();
            apiKey.setId(metadata.getId());
            apiKey.setOwnerId(metadata.getOwnerId());
            apiKey.setKeyPrefix(prefix);
            apiKey.setKeyHash(metadata.getKeyHash());
            apiKey.setTier(metadata.getTier());
            apiKey.setScopes(metadata.getScopes());
            apiKey.setRevoked(metadata.isRevoked());
            return Optional.of(apiKey);
        }

        // 2. Cache miss - query DB by 20-character prefix first
        Optional<ApiKey> optionalApiKey = apiKeyRepository.findByKeyPrefix(prefix);
        boolean isLegacyMatch = false;
        String legacyPrefix = rawKey.substring(0, LEGACY_KEY_PREFIX_LENGTH);

        if (optionalApiKey.isEmpty()) {
            optionalApiKey = apiKeyRepository.findByKeyPrefix(legacyPrefix);
            isLegacyMatch = optionalApiKey.isPresent();
            if (optionalApiKey.isEmpty()) {
                // Another concurrent thread may have just committed the upgrade to the 20-char prefix
                optionalApiKey = apiKeyRepository.findByKeyPrefix(prefix);
            }
        }

        if (optionalApiKey.isEmpty()) {
            return Optional.empty();
        }

        ApiKey apiKey = optionalApiKey.get();

        if (apiKey.isRevoked()) {
            return Optional.empty();
        }

        boolean isValid = hashUtil.verify(rawKey, apiKey.getKeyHash());
        if (!isValid) {
            return Optional.empty();
        }

        // Enforce authoritative tenant-level tier if configured
        if (tenantRepository != null && apiKey.getOwnerId() != null) {
            tenantRepository.findById(apiKey.getOwnerId())
                    .ifPresent(tenant -> apiKey.setTier(tenant.getTier()));
        }

        // 3. Lazy-upgrade legacy 12-char prefix only AFTER successful hash verification
        String cacheKeyPrefix = prefix;
        if (isLegacyMatch) {
            boolean upgraded = upgradeLegacyPrefixSafely(apiKey.getId(), legacyPrefix, prefix);
            if (upgraded) {
                apiKey.setKeyPrefix(prefix);
                metadataCache.evict(legacyPrefix);
            } else {
                cacheKeyPrefix = apiKey.getKeyPrefix();
            }
        }

        // 4. Populate cache for next request
        ApiKeyMetadata metadata = new ApiKeyMetadata(
                apiKey.getId(),
                apiKey.getOwnerId(),
                apiKey.getKeyHash(),
                apiKey.getTier(),
                apiKey.getScopes(),
                apiKey.isRevoked()
        );
        metadataCache.put(cacheKeyPrefix, metadata);

        return Optional.of(apiKey);
    }

    private boolean upgradeLegacyPrefixSafely(Long id, String legacyPrefix, String newPrefix) {
        try {
            TransactionTemplate tx = new TransactionTemplate(transactionManager);
            tx.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
            Integer updated = tx.execute(status ->
                    apiKeyRepository.upgradeKeyPrefixIfLegacy(id, legacyPrefix, newPrefix)
            );
            return updated != null && updated > 0;
        } catch (DataIntegrityViolationException e) {
            log.warn("Concurrent or conflicting prefix upgrade for key id={}: {}", id, e.getMessage());
            return false;
        }
    }


    @Transactional
    public void revoke(Long id) {
        ApiKey apiKey = apiKeyRepository.findById(id).orElseThrow(() -> new IllegalArgumentException("API key not found"));
        apiKey.setRevoked(true);
        apiKeyRepository.save(apiKey);

        // CRITICAL: Evict cache immediately. Without this, revoked key works for up to 60s
        metadataCache.evict(apiKey.getKeyPrefix());
    }

    @Transactional(readOnly = true)
    public List<ApiKeyResponse> listKeys() {
        return apiKeyRepository.findAll().stream()
                .map(this::mapToResponse)
                .toList();
    }

    private ApiKeyResponse mapToResponse(ApiKey apiKey) {
        ApiKeyResponse response = new ApiKeyResponse();
        response.setId(apiKey.getId());
        response.setOwnerId(apiKey.getOwnerId());
        response.setTier(apiKey.getTier());
        response.setScopes(apiKey.getScopes());
        response.setRevoked(apiKey.isRevoked());
        response.setCreatedAt(apiKey.getCreatedAt());
        return response;
    }
}