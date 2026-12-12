package com.gateway.ratelimit;

import com.gateway.BaseIntegrationTest;
import com.gateway.apikey.dto.ApiKeyCreateRequest;
import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.resttestclient.TestRestTemplate;
import org.springframework.boot.resttestclient.autoconfigure.AutoConfigureTestRestTemplate;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

@AutoConfigureTestRestTemplate
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class TenantQuotaIsolationIntegrationTest extends BaseIntegrationTest {

    @LocalServerPort
    private int port;

    @Autowired
    private TestRestTemplate restTemplate;

    private String url(String path) {
        return "http://localhost:" + port + path;
    }

    private ResponseEntity<String> createKeyRaw(long ownerId, String tier) {
        ApiKeyCreateRequest req = new ApiKeyCreateRequest();
        req.setOwnerId(ownerId);
        req.setTier(tier);
        req.setScopes(new String[]{"read"});

        return restTemplate
                .withBasicAuth("admin", "admin")
                .postForEntity(url("/admin/api-keys"), req, String.class);
    }

    private String createKey(long ownerId, String tier) {
        ResponseEntity<String> resp = createKeyRaw(ownerId, tier);
        assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        return JsonPath.read(resp.getBody(), "$.apiKey");
    }

    private ResponseEntity<String> callProtected(String rawKey) {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-API-Key", rawKey);
        return restTemplate.exchange(
                url("/v1/example-resource"),
                HttpMethod.GET,
                new HttpEntity<>(headers),
                String.class
        );
    }

    @Test
    void multipleKeysOfSameTenantShareQuotaWhileSeparateTenantRemainsIsolated() {
        String tenantAKey1 = createKey(501L, "STARTER");
        String tenantAKey2 = createKey(501L, "STARTER");
        String tenantBKey1 = createKey(502L, "PRO");

        // Tenant A burst = 10: consume 6 with key1 and 4 with key2
        for (int i = 0; i < 6; i++) {
            assertThat(callProtected(tenantAKey1).getStatusCode()).isEqualTo(HttpStatus.OK);
        }
        for (int i = 0; i < 4; i++) {
            assertThat(callProtected(tenantAKey2).getStatusCode()).isEqualTo(HttpStatus.OK);
        }

        // 11th request from Tenant A (via either key) must be throttled with 429
        assertThat(callProtected(tenantAKey1).getStatusCode()).isEqualTo(HttpStatus.TOO_MANY_REQUESTS);
        assertThat(callProtected(tenantAKey2).getStatusCode()).isEqualTo(HttpStatus.TOO_MANY_REQUESTS);

        // Tenant B (PRO, limit=600) remains completely isolated
        ResponseEntity<String> bResp = callProtected(tenantBKey1);
        assertThat(bResp.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(bResp.getHeaders().getFirst("X-RateLimit-Limit")).isEqualTo("600");
    }

    @Test
    void rejectsMixedTierAndInvalidTierAndSupportsAuthoritativeUpgradeAndDowngrade() {
        String key1 = createKey(503L, "STARTER");

        // Mixed-tier key creation for same tenant must be rejected (400 Bad Request)
        ResponseEntity<String> mixedResp = createKeyRaw(503L, "PRO");
        assertThat(mixedResp.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);

        // Invalid tier name must be rejected (400 Bad Request)
        ResponseEntity<String> invalidTierResp = createKeyRaw(504L, "ULTRA_MAX");
        assertThat(invalidTierResp.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);

        // Exhaust STARTER burst (10)
        for (int i = 0; i < 10; i++) {
            assertThat(callProtected(key1).getStatusCode()).isEqualTo(HttpStatus.OK);
        }
        assertThat(callProtected(key1).getStatusCode()).isEqualTo(HttpStatus.TOO_MANY_REQUESTS);

        // Upgrade tenant 503L from STARTER -> PRO: bucket is invalidated & recreated with PRO (600 rpm)
        ResponseEntity<String> upResp = restTemplate
                .withBasicAuth("admin", "admin")
                .exchange(
                        url("/admin/tenants/503/tier"),
                        HttpMethod.PUT,
                        new HttpEntity<>(Map.of("tier", "PRO")),
                        String.class
                );
        assertThat(upResp.getStatusCode()).isEqualTo(HttpStatus.OK);

        ResponseEntity<String> afterUpgrade = callProtected(key1);
        assertThat(afterUpgrade.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(afterUpgrade.getHeaders().getFirst("X-RateLimit-Limit")).isEqualTo("600");

        // Downgrade tenant 503L from PRO -> STARTER: bucket is invalidated & recreated with STARTER (60 rpm)
        ResponseEntity<String> downResp = restTemplate
                .withBasicAuth("admin", "admin")
                .exchange(
                        url("/admin/tenants/503/tier"),
                        HttpMethod.PUT,
                        new HttpEntity<>(Map.of("tier", "STARTER")),
                        String.class
                );
        assertThat(downResp.getStatusCode()).isEqualTo(HttpStatus.OK);

        ResponseEntity<String> afterDowngrade = callProtected(key1);
        assertThat(afterDowngrade.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(afterDowngrade.getHeaders().getFirst("X-RateLimit-Limit")).isEqualTo("60");
    }
}
