CREATE TABLE tenants (
    owner_id BIGINT PRIMARY KEY,
    tier VARCHAR(30) NOT NULL REFERENCES rate_limit_tiers(tier),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO tenants (owner_id, tier)
SELECT DISTINCT ON (owner_id) owner_id, tier
FROM api_keys
ORDER BY owner_id, id ASC
ON CONFLICT (owner_id) DO NOTHING;
