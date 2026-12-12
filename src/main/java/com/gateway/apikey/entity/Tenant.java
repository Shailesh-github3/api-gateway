package com.gateway.apikey.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Table;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

import java.time.LocalDateTime;

@Entity
@Table(name = "tenants")
@Getter
@Setter
@NoArgsConstructor
public class Tenant {

    @Id
    @Column(name = "owner_id")
    private Long ownerId;

    @Column(name = "tier", nullable = false, length = 30)
    private String tier;

    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    public Tenant(Long ownerId, String tier) {
        this.ownerId = ownerId;
        this.tier = tier;
    }

    @PrePersist
    @PreUpdate
    protected void onSave() {
        this.updatedAt = LocalDateTime.now();
    }
}
