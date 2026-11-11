"""Additional exact year-level and cross-field diagnostics; read-only sources."""
from pathlib import Path
import sys, csv
ROOT=Path(__file__).resolve().parents[2]
if (ROOT/'tmp/phase1/deps').exists(): sys.path.insert(0,str(ROOT/'tmp/phase1/deps'))
import duckdb
OUT=ROOT/'docs/reports/phase-01-profiling/evidence'
c=duckdb.connect()
c.execute("SET threads=2; SET memory_limit='3GB'; SET preserve_insertion_order=false")
def q(x): return "'"+str(x).replace("'","''")+"'"
c.execute('SET temp_directory='+q((ROOT/'tmp/phase1/supplement').as_posix()))
glob=(ROOT/'data/Yellow Taxi Trip Record Data/*/*.parquet').as_posix()
c.execute("CREATE VIEW t AS SELECT *, regexp_extract(filename,'([0-9]{4})-[0-9]{2}\\.parquet$',1) AS file_year, epoch(tpep_dropoff_datetime-tpep_pickup_datetime)/60.0 AS minutes FROM read_parquet("+q(glob)+",union_by_name=true,filename=true)")
def save(name,sql):
    cur=c.execute(sql); names=[x[0] for x in cur.description]; rows=cur.fetchall()
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(names); w.writerows(rows)
    print(name,len(rows),flush=True)
for field in ['trip_distance','total_amount','fare_amount','tip_amount','minutes']:
    save('year_numeric_'+field+'.csv',f'SELECT file_year,nonnull,min,max,mean,qs[1] AS p01,qs[2] AS q1,qs[3] AS median,qs[4] AS q3,qs[5] AS p99 FROM (SELECT file_year,count({field}) AS nonnull,min({field}) AS min,max({field}) AS max,avg({field}) AS mean,quantile_cont({field},[0.01,0.25,0.5,0.75,0.99]) AS qs FROM t GROUP BY 1) ORDER BY 1')
save('cross_field_review.csv',"""SELECT file_year,count(*) AS rows,
count(*) FILTER(WHERE passenger_count IS NULL AND RatecodeID IS NULL AND store_and_fwd_flag IS NULL) AS three_fields_null,
count(*) FILTER(WHERE total_amount<0 AND fare_amount<0) AS negative_total_and_fare,
count(*) FILTER(WHERE total_amount<0 AND trip_distance=0) AS negative_total_zero_distance,
count(*) FILTER(WHERE payment_type=2 AND tip_amount>0) AS cash_positive_recorded_tip,
count(*) FILTER(WHERE trip_distance>0 AND minutes>0) AS speed_eligible,
median(trip_distance/(minutes/60.0)) FILTER(WHERE trip_distance>0 AND minutes>0) AS median_speed_mph,
count(*) FILTER(WHERE cbd_congestion_fee IS NOT NULL) AS cbd_nonnull,
count(*) FILTER(WHERE cbd_congestion_fee>0) AS cbd_positive
FROM t GROUP BY 1 ORDER BY 1""")
save('calendar_month_counts.csv',"SELECT strftime(tpep_pickup_datetime,'%Y-%m') AS pickup_month,count(*) AS rows FROM t GROUP BY 1 ORDER BY 1")
save('pickup_daily_coverage.csv',"SELECT CAST(tpep_pickup_datetime AS DATE) AS pickup_date,count(*) AS rows FROM t WHERE tpep_pickup_datetime >= TIMESTAMP '2024-01-01' AND tpep_pickup_datetime < TIMESTAMP '2026-01-01' GROUP BY 1 ORDER BY 1")
save('duration_examples.csv',"SELECT file_year,filename,tpep_pickup_datetime,tpep_dropoff_datetime,trip_distance,minutes,total_amount FROM t ORDER BY minutes DESC NULLS LAST LIMIT 5")
