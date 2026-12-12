package com.gateway.apikey.controller;

import com.gateway.apikey.service.ApiKeyService;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/admin/tenants")
@RequiredArgsConstructor
public class AdminTenantController {

    private final ApiKeyService apiKeyService;

    @PutMapping("/{ownerId}/tier")
    public ResponseEntity<Map<String, Object>> updateTenantTier(
            @PathVariable Long ownerId,
            @RequestBody TierUpdateRequest request) {
        apiKeyService.updateTenantTier(ownerId, request.getTier());
        return ResponseEntity.ok(Map.of("ownerId", ownerId, "tier", request.getTier()));
    }

    @Data
    public static class TierUpdateRequest {
        @NotBlank
        private String tier;
    }
}
