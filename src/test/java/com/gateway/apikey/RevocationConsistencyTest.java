package com.gateway.apikey;

import com.gateway.apikey.dto.ApiKeyMetadata;
import com.gateway.apikey.entity.ApiKey;
import com.gateway.apikey.repository.ApiKeyRepository;
import com.gateway.apikey.service.ApiKeyMetadataCache;
import com.gateway.apikey.service.ApiKeyService;
import com.gateway.common.util.HashUtil;
import com.gateway.common.util.KeyGenerator;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.redis.RedisConnectionFailureException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.transaction.PlatformTransactionManager;
import tools.jackson.databind.ObjectMapper;

import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RevocationConsistencyTest {

    @Mock
    private ApiKeyRepository apiKeyRepository;

    @Mock
    private StringRedisTemplate redisTemplate;

    @Mock
    private ValueOperations<String, String> valueOps;

    @Mock
    private PlatformTransactionManager transactionManager;

    private KeyGenerator keyGenerator;
    private HashUtil hashUtil;
    private ObjectMapper objectMapper;
    private ApiKeyMetadataCache metadataCache;
    private ApiKeyService apiKeyService;

    @BeforeEach
    void setUp() {
        keyGenerator = new KeyGenerator();
        hashUtil = new HashUtil();
        objectMapper = new ObjectMapper();
        lenient().when(redisTemplate.opsForValue()).thenReturn(valueOps);
        metadataCache = new ApiKeyMetadataCache(redisTemplate, objectMapper);
        apiKeyService = new ApiKeyService(apiKeyRepository, keyGenerator, metadataCache, hashUtil, transactionManager);
    }

    @Test
    void revokeWithRedisAvailableEvictsCacheAndRejectsSubsequentVerify() {
        String rawKey = keyGenerator.generate();
        String prefix = rawKey.substring(0, ApiKeyService.KEY_PREFIX_LENGTH);

        ApiKey entity = new ApiKey();
        entity.setId(1L);
        entity.setOwnerId(10L);
        entity.setKeyPrefix(prefix);
        entity.setKeyHash(hashUtil.hash(rawKey));
        entity.setTier("PRO");
        entity.setScopes(new String[]{"read"});
        entity.setRevoked(false);

        when(apiKeyRepository.findById(1L)).thenReturn(Optional.of(entity));
        when(apiKeyRepository.findByKeyPrefix(prefix)).thenReturn(Optional.of(entity));

        apiKeyService.revoke(1L);

        assertThat(entity.isRevoked()).isTrue();
        verify(redisTemplate).delete("apikey:meta:" + prefix);
        assertThat(apiKeyService.verify(rawKey)).isEmpty();
    }

    @Test
    void revokeDuringRedisFailureSucceedsInDbWhileStaleCacheRemainsUntilExpiry() throws Exception {
        String rawKey = keyGenerator.generate();
        String prefix = rawKey.substring(0, ApiKeyService.KEY_PREFIX_LENGTH);

        ApiKey entity = new ApiKey();
        entity.setId(2L);
        entity.setOwnerId(10L);
        entity.setKeyPrefix(prefix);
        entity.setKeyHash(hashUtil.hash(rawKey));
        entity.setTier("PRO");
        entity.setScopes(new String[]{"read"});
        entity.setRevoked(false);

        String cachedJson = objectMapper.writeValueAsString(
                new ApiKeyMetadata(2L, 10L, entity.getKeyHash(), "PRO", new String[]{"read"}, false)
        );
        AtomicReference<String> redisSlot = new AtomicReference<>(cachedJson);

        when(apiKeyRepository.findById(2L)).thenReturn(Optional.of(entity));
        when(apiKeyRepository.findByKeyPrefix(prefix)).thenReturn(Optional.of(entity));
        doThrow(new RedisConnectionFailureException("Redis down"))
                .when(redisTemplate).delete("apikey:meta:" + prefix);
        when(valueOps.get("apikey:meta:" + prefix)).thenAnswer(inv -> redisSlot.get());

        // Revoke completes DB update without throwing even when Redis delete fails
        apiKeyService.revoke(2L);
        assertThat(entity.isRevoked()).isTrue();

        // While stale cache entry remains in Redis (before 60s TTL), verify() hits stale cache
        assertThat(apiKeyService.verify(rawKey)).isPresent();

        // Once cache TTL expires (slot becomes null), DB lookup observes revoked=true and rejects
        redisSlot.set(null);
        assertThat(apiKeyService.verify(rawKey)).isEmpty();
    }

    @Test
    void concurrentReadBeforeRevokeCanRepopulateStaleCacheUntilTtlExpiry() throws Exception {
        String rawKey = keyGenerator.generate();
        String prefix = rawKey.substring(0, ApiKeyService.KEY_PREFIX_LENGTH);
        String hash = hashUtil.hash(rawKey);

        ApiKey staleSnapshot = new ApiKey();
        staleSnapshot.setId(3L);
        staleSnapshot.setOwnerId(10L);
        staleSnapshot.setKeyPrefix(prefix);
        staleSnapshot.setKeyHash(hash);
        staleSnapshot.setTier("PRO");
        staleSnapshot.setScopes(new String[]{"read"});
        staleSnapshot.setRevoked(false);

        AtomicReference<String> redisSlot = new AtomicReference<>(null);
        when(valueOps.get("apikey:meta:" + prefix)).thenAnswer(inv -> redisSlot.get());
        lenient().doAnswer(inv -> {
            redisSlot.set(inv.getArgument(1));
            return null;
        }).when(valueOps).set(anyString(), anyString(), any(java.time.Duration.class));

        // Simulate concurrent verify() reading pre-revoke DB snapshot
        when(apiKeyRepository.findByKeyPrefix(prefix)).thenReturn(Optional.of(staleSnapshot));
        assertThat(apiKeyService.verify(rawKey)).isPresent();
        assertThat(redisSlot.get()).isNotNull();

        // Even after DB row is marked revoked, if a concurrent write repopulates cache, cache serves until TTL expiry
        staleSnapshot.setRevoked(true);
        assertThat(apiKeyService.verify(rawKey)).isPresent();

        // After TTL expiry, verify() queries DB and rejects
        redisSlot.set(null);
        assertThat(apiKeyService.verify(rawKey)).isEmpty();
    }
}
