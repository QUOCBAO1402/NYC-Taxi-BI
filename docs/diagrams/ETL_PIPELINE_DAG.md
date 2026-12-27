# Sơ đồ Luồng Tự động hóa ETL Pipeline (Mage.ai + dbt + DuckDB)

```mermaid
flowchart LR
    S1["1. Custom Block<br/>init_duckdb<br/>(Tạo schemas + etl.metadata)"]
    S2["2. Data Loader<br/>get_lset_cet<br/>(Đọc watermark + SHA-256)"]
    S3A["3a. Loader<br/>load_stage_trips<br/>(DuckDB read_parquet)"]
    S3B["3b. Loader<br/>load_stage_zones<br/>(read_csv_auto)"]
    S3C["3c. Loader<br/>load_stage_boundary<br/>(spatial ST_Read)"]
    S4["4. dbt Models<br/>7 Dimensions (dds)<br/>(SCD1 / Table)"]
    S5["5. dbt Model<br/>Fact_Taxi_Trip (dds)<br/>(SHA-256 Key + 10 FKs)"]
    S6["6. dbt Test<br/>Integrity & Reconcile<br/>(Fail-fast Gate)"]
    S7["7. dbt OLAP Models<br/>3 Cubes + 2 Aggs<br/>(ROLLUP / CUBE)"]
    S8["8. Data Exporter<br/>export_parquet<br/>(COPY TO PARQUET + GeoJSON)"]

    S1 --> S2
    S2 --> S3A & S3B & S3C
    S3A & S3B & S3C --> S4
    S4 --> S5
    S5 --> S6
    S6 -->|PASS 100%| S7
    S7 --> S8
```
