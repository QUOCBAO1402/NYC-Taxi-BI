{% snapshot snap_dim_location %}

{{
    config(
        target_schema='dds',
        unique_key='location_id',
        strategy='check',
        check_cols=['borough', 'zone', 'service_zone']
    )
}}

-- SCD Type 2 Snapshot theo dõi lịch sử thay đổi thuộc tính vùng taxi NYC (Borough, Zone, ServiceZone)
SELECT
    CAST(location_id AS INTEGER)                                          AS location_id,
    CAST(COALESCE(NULLIF(TRIM(borough), ''), 'Unknown') AS VARCHAR(50))   AS borough,
    CAST(COALESCE(NULLIF(TRIM(zone), ''), 'Unknown') AS VARCHAR(100))     AS zone,
    CAST(COALESCE(NULLIF(TRIM(service_zone), ''), 'N/A') AS VARCHAR(50))  AS service_zone
FROM {{ source('stage', 'taxi_zone_lookup') }}
WHERE location_id IS NOT NULL

{% endsnapshot %}
