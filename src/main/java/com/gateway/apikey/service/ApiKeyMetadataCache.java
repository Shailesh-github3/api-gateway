package com.gateway.apikey.service;


import tools.jackson.core.JacksonException;
import com.gateway.apikey.dto.ApiKeyMetadata;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import tools.jackson.databind.ObjectMapper;

import java.time.Duration;
import java.util.Optional;

@Slf4j
@Service
@RequiredArgsConstructor
public class ApiKeyMetadataCache {

    private final StringRedisTemplate redisTemplate;
    private final ObjectMapper objectMapper;

    private static final String KEY_PREFIX = "apikey:meta:";
    private static final Duration TTL = Duration.ofSeconds(60);

    public Optional<ApiKeyMetadata> get(String prefix) {
        try {
            String json = redisTemplate.opsForValue().get(KEY_PREFIX + prefix);
            if (json == null) {
                return Optional.empty();
            }
            return Optional.of(objectMapper.readValue(json, ApiKeyMetadata.class));
        } catch (JacksonException e) {
            log.error("Failed to deserialize cached metadata for prefix: {}", prefix, e);
            try {
                redisTemplate.delete(KEY_PREFIX + prefix); // Evict corrupted entry
            } catch (Exception ex) {
                log.warn("Failed to delete corrupted cache entry for prefix: {}", prefix, ex);
            }
            return Optional.empty();
        } catch (Exception e) {
            // Graceful degradation: fall back to PostgreSQL when Redis is unavailable or times out
            log.warn("Redis cache lookup failed for prefix {}; falling back to PostgreSQL: {}", prefix, e.getMessage());
            return Optional.empty();
        }
    }

    public void put(String prefix, ApiKeyMetadata metadata) {
        try {
            String json = objectMapper.writeValueAsString(metadata);
            redisTemplate.opsForValue().set(KEY_PREFIX + prefix, json, TTL);
        } catch (JacksonException e) {
            log.error("Failed to serialize metadata for prefix: {}", prefix, e);
        } catch (Exception e) {
            // Fail silently - cache is an optimization, not a requirement
            log.warn("Redis cache write failed for prefix {}: {}", prefix, e.getMessage());
        }
    }

    public void evict(String prefix) {
        try {
            redisTemplate.delete(KEY_PREFIX + prefix);
        } catch (Exception e) {
            log.warn("Redis cache eviction failed for prefix {}: {}", prefix, e.getMessage());
        }
    }

}
