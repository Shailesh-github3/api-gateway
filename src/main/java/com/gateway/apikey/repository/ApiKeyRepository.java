package com.gateway.apikey.repository;

import com.gateway.apikey.entity.ApiKey;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.List;
import java.util.Optional;

public interface ApiKeyRepository extends JpaRepository<ApiKey, Long> {
    Optional<ApiKey> findByKeyPrefix(String keyPrefix);

    List<ApiKey> findAllByOwnerId(Long ownerId);

    @Modifying
    @Query("UPDATE ApiKey a SET a.keyPrefix = :newPrefix WHERE a.id = :id AND a.keyPrefix = :legacyPrefix")
    int upgradeKeyPrefixIfLegacy(@Param("id") Long id,
                                 @Param("legacyPrefix") String legacyPrefix,
                                 @Param("newPrefix") String newPrefix);

    @Modifying
    @Query("UPDATE ApiKey a SET a.tier = :tier WHERE a.ownerId = :ownerId")
    int updateTierByOwnerId(@Param("ownerId") Long ownerId, @Param("tier") String tier);
}
