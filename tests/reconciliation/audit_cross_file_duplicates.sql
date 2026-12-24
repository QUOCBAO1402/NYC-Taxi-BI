-- Optional full scan. Review matches; identical attributes are not proof of identity.
SELECT count(*) AS candidate_groups, coalesce(sum(n), 0) AS candidate_rows
FROM (
    SELECT count(*) AS n FROM stage.yellow_tripdata
    GROUP BY vendor_id, pickup_datetime, dropoff_datetime, passenger_count,
             trip_distance_miles, rate_code_id, store_and_forward_flag,
             pickup_location_id, dropoff_location_id, payment_type,
             fare_amount_usd, extra_usd, mta_tax_usd, tip_amount_usd,
             tolls_amount_usd, improvement_surcharge_usd, total_amount_usd,
             congestion_surcharge_usd, airport_fee_usd, cbd_congestion_fee_usd
    HAVING count(DISTINCT source_file) > 1
) AS candidates;
