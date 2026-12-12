package com.gateway.apikey;

import com.gateway.BaseIntegrationTest;
import com.gateway.apikey.dto.ApiKeyCreateRequest;
import com.gateway.apikey.repository.ApiKeyRepository;
import com.gateway.apikey.service.ApiKeyMetadataCache;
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

import static org.assertj.core.api.Assertions.assertThat;

@AutoConfigureTestRestTemplate
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ApiKeyCacheIntegrationTest extends BaseIntegrationTest {

    @LocalServerPort
    private int port;

    @Autowired
    private TestRestTemplate restTemplate;

    @Autowired
    private ApiKeyMetadataCache metadataCache;

    @Autowired
    private ApiKeyRepository apiKeyRepository;

    @Test
    void revokeShouldImmediatelyEvictCache() {

        ApiKeyCreateRequest createRequest = new ApiKeyCreateRequest();
        createRequest.setOwnerId(1L);
        createRequest.setTier("STARTER");
        createRequest.setScopes(new String[]{"read"});

        ResponseEntity<String> createResponse = restTemplate
                .withBasicAuth("admin", "admin")
                .postForEntity(
                        url("/admin/api-keys"),
                        createRequest,
                        String.class
                );

        assertThat(createResponse.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(createResponse.getBody()).isNotNull();

        String rawKey = extractKeyFromResponse(createResponse.getBody());
        assertThat(rawKey).isNotBlank();

        HttpHeaders apiKeyHeaders = new HttpHeaders();
        apiKeyHeaders.set("X-API-Key", rawKey);

        HttpEntity<Void> apiKeyRequest = new HttpEntity<>(apiKeyHeaders);

        ResponseEntity<String> authResponse =
                restTemplate.exchange(
                        url("/v1/example-resource"),
                        HttpMethod.GET,
                        apiKeyRequest,
                        String.class
                );

        assertThat(authResponse.getStatusCode()).isEqualTo(HttpStatus.OK);

        String prefix = rawKey.substring(0, 20);
        assertThat(metadataCache.get(prefix)).isPresent();

        Long keyId = getKeyIdFromPrefix(prefix);
        assertThat(keyId).isNotNull();

        ResponseEntity<Void> revokeResponse =
                restTemplate
                        .withBasicAuth("admin", "admin")
                        .exchange(
                                url("/admin/api-keys/" + keyId),
                                HttpMethod.DELETE,
                                HttpEntity.EMPTY,
                                Void.class
                        );

        assertThat(revokeResponse.getStatusCode()).isEqualTo(HttpStatus.NO_CONTENT);

        assertThat(metadataCache.get(prefix)).isEmpty();

        HttpHeaders revokedKeyHeaders = new HttpHeaders();
        revokedKeyHeaders.set("X-API-Key", rawKey);

        HttpEntity<Void> revokedKeyRequest = new HttpEntity<>(revokedKeyHeaders);

        ResponseEntity<String> revokedResponse =
                restTemplate.exchange(
                        url("/v1/example-resource"),
                        HttpMethod.GET,
                        revokedKeyRequest,
                        String.class
                );

        assertThat(revokedResponse.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void shouldPersist20CharUniquePrefixesAndVerifyLookup() {
        ApiKeyCreateRequest req1 = new ApiKeyCreateRequest();
        req1.setOwnerId(2L);
        req1.setTier("PRO");
        req1.setScopes(new String[]{"read"});

        ApiKeyCreateRequest req2 = new ApiKeyCreateRequest();
        req2.setOwnerId(2L);
        req2.setTier("PRO");
        req2.setScopes(new String[]{"read"});

        ResponseEntity<String> k1Resp = restTemplate
                .withBasicAuth("admin", "admin")
                .postForEntity(url("/admin/api-keys"), req1, String.class);
        ResponseEntity<String> k2Resp = restTemplate
                .withBasicAuth("admin", "admin")
                .postForEntity(url("/admin/api-keys"), req2, String.class);

        assertThat(k1Resp.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(k2Resp.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        String raw1 = extractKeyFromResponse(k1Resp.getBody());
        String raw2 = extractKeyFromResponse(k2Resp.getBody());
        assertThat(raw1.length()).isEqualTo(40);
        assertThat(raw2.length()).isEqualTo(40);

        String prefix1 = raw1.substring(0, 20);
        String prefix2 = raw2.substring(0, 20);
        assertThat(prefix1).isNotEqualTo(prefix2);
        assertThat(apiKeyRepository.findByKeyPrefix(prefix1)).isPresent();
        assertThat(apiKeyRepository.findByKeyPrefix(prefix2)).isPresent();

        HttpHeaders truncatedHeaders = new HttpHeaders();
        truncatedHeaders.set("X-API-Key", raw1.substring(0, 12));
        ResponseEntity<String> truncatedResp = restTemplate.exchange(
                url("/v1/example-resource"),
                HttpMethod.GET,
                new HttpEntity<>(truncatedHeaders),
                String.class
        );
        assertThat(truncatedResp.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    private String url(String path) {
        return "http://localhost:" + port + path;
    }

    private String extractKeyFromResponse(String body) {
        return JsonPath.read(body, "$.apiKey");
    }

    private Long getKeyIdFromPrefix(String prefix) {
        return apiKeyRepository
                .findByKeyPrefix(prefix)
                .orElseThrow()
                .getId();
    }
}
