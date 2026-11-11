"""Inspect arithmetic residuals without changing source fare fields."""
from pathlib import Path
import sys,csv
ROOT=Path(__file__).resolve().parents[1]
if (ROOT/'tmp/phase1/deps').exists():sys.path.insert(0,str(ROOT/'tmp/phase1/deps'))
import duckdb
c=duckdb.connect()
c.execute("SET threads=2; SET memory_limit='1GB'")
g=(ROOT/'data/Yellow Taxi Trip Record Data/*/*.parquet').as_posix().replace("'","''")
sql=f"""WITH t AS (
SELECT regexp_extract(filename,'([0-9]{{4}})-[0-9]{{2}}\\.parquet$',1) AS file_year,VendorID,
round(total_amount-(fare_amount+extra+mta_tax+tip_amount+tolls_amount+improvement_surcharge+congestion_surcharge+Airport_fee+coalesce(cbd_congestion_fee,0)),2) AS residual
FROM read_parquet('{g}',union_by_name=true,filename=true)
), grouped AS (SELECT file_year,VendorID,residual,count(*) AS rows FROM t WHERE residual IS NOT NULL GROUP BY 1,2,3)
SELECT * FROM grouped QUALIFY row_number() OVER(PARTITION BY file_year,VendorID ORDER BY rows DESC,residual)<=5 ORDER BY file_year,VendorID,rows DESC"""
cur=c.execute(sql)
with (ROOT/'docs/reports/phase-01-profiling/evidence/amount_residual_modes.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow([x[0] for x in cur.description]);w.writerows(cur.fetchall())
