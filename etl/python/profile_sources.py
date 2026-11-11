"""Read-only full-population source profiling for phase 1.

Run from any directory: python etl/python/profile_sources.py
Outputs aggregated evidence only; never overwrites source files.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL_DEPS = ROOT / 'tmp/phase1/deps'
if LOCAL_DEPS.exists():
    sys.path.insert(0, str(LOCAL_DEPS))
import duckdb
import shapefile
from shapely.geometry import shape
from shapely.validation import explain_validity
from pyproj import CRS

OUT = ROOT / 'docs/reports/phase-01-profiling/evidence'
META = ROOT / 'metadata/data-dictionary'
OUT.mkdir(parents=True, exist_ok=True)
META.mkdir(parents=True, exist_ok=True)
TMP = ROOT / 'tmp/phase1/duckdb'
TMP.mkdir(parents=True, exist_ok=True)


def q(s):
    return "'" + str(s).replace("'", "''") + "'"


def ident(s):
    return '"' + s.replace('"', '""') + '"'


def write_csv(name, rows, dest=OUT):
    rows = list(rows)
    if not rows:
        return
    with (dest / name).open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def query(sql):
    c = db.execute(sql)
    names = [d[0] for d in c.description]
    return [dict(zip(names, row)) for row in c.fetchall()]


def log(s):
    print(s, flush=True)


db = duckdb.connect()  # In-memory analytical engine; no application database.
db.execute("SET threads=4")
db.execute("SET memory_limit='3GB'")
db.execute('SET temp_directory=' + q(TMP.as_posix()))
db.execute('SET preserve_insertion_order=false')
files = sorted((ROOT / 'data/Yellow Taxi Trip Record Data').rglob('*.parquet'))
expected = {f'yellow_tripdata_{y}-{m:02}.parquet' for y in (2024, 2025) for m in range(1, 13)}
assert {p.name for p in files} == expected and len(files) == 24
sources = sorted(p for p in (ROOT / 'data').rglob('*') if p.is_file() and p.suffix.lower() in {'.parquet', '.csv', '.shp', '.shx', '.dbf', '.prj', '.cpg'})
baseline = [{'path': p.relative_to(ROOT).as_posix(), 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in sources]
write_csv('source_manifest.csv', baseline, META)
log('Source manifest: ' + str(len(baseline)) + ' files hashed')
lookup = ROOT / 'data/Taxi Zones Lookup/taxi+_zone_lookup.csv'
db.execute('CREATE VIEW zones AS SELECT * FROM read_csv_auto(' + q(lookup.as_posix()) + ')')
inventory, schemas, monthly, nulls, categorical, numeric, rules_out, duplicates, examples = [], [], [], [], [], [], [], [], []
all_start = time.monotonic()
money = ['fare_amount', 'extra', 'mta_tax', 'tip_amount', 'tolls_amount', 'improvement_surcharge', 'total_amount', 'congestion_surcharge', 'Airport_fee', 'cbd_congestion_fee']
cats = ['VendorID', 'passenger_count', 'RatecodeID', 'store_and_fwd_flag', 'payment_type', 'PULocationID', 'DOLocationID']
schema_by_file = {}
for path in files:
    started = time.monotonic()
    month = path.stem.removeprefix('yellow_tripdata_')
    year = int(month[:4])
    source = 'read_parquet(' + q(path.as_posix()) + ')'
    desc = db.execute('DESCRIBE SELECT * FROM ' + source).fetchall()
    cols = [x[0] for x in desc]
    schema_by_file[month] = cols
    for order, (name, dtype, *_rest) in enumerate(desc, 1):
        schemas.append({'file_month': month, 'position': order, 'column': name, 'type': dtype})
    meta = query('SELECT num_rows, num_row_groups, created_by FROM parquet_file_metadata(' + q(path.as_posix()) + ')')[0]
    inventory.append({'file_month': month, 'path': path.relative_to(ROOT).as_posix(), 'bytes': path.stat().st_size, 'columns': len(cols), **meta})
    db.execute('CREATE OR REPLACE VIEW trips AS SELECT *, epoch(tpep_dropoff_datetime-tpep_pickup_datetime)/60.0 AS duration_minutes FROM ' + source)
    start = month + '-01'
    end = f'{year + (month[5:] == "12")}-{int(month[5:]) % 12 + 1:02}-01'
    rules = {
        'pickup_outside_file_month': f"tpep_pickup_datetime < TIMESTAMP '{start}' OR tpep_pickup_datetime >= TIMESTAMP '{end}'",
        'pickup_outside_selected_years': "tpep_pickup_datetime < TIMESTAMP '2024-01-01' OR tpep_pickup_datetime >= TIMESTAMP '2026-01-01'",
        'dropoff_before_pickup': 'duration_minutes < 0',
        'zero_duration': 'duration_minutes = 0',
        'duration_over_180min_review': 'duration_minutes > 180',
        'negative_distance': 'trip_distance < 0',
        'zero_distance': 'trip_distance = 0',
        'distance_over_100mi_review': 'trip_distance > 100 AND isfinite(trip_distance)',
        'speed_over_80mph_review': 'duration_minutes > 0 AND trip_distance > 0 AND trip_distance / (duration_minutes/60.0) > 80',
        'negative_fare': 'fare_amount < 0',
        'negative_total': 'total_amount < 0',
        'zero_total': 'total_amount = 0',
        'total_over_500usd_review': 'total_amount > 500 AND isfinite(total_amount)',
        'negative_tip': 'tip_amount < 0',
        'passenger_zero': 'passenger_count = 0',
        'passenger_outside_0_to_6_review': 'passenger_count < 0 OR passenger_count > 6',
        'vendor_not_in_current_dictionary': 'VendorID NOT IN (1,2,6,7)',
        'ratecode_not_in_current_dictionary': 'RatecodeID NOT IN (1,2,3,4,5,6,99)',
        'ratecode_unknown_99': 'RatecodeID = 99',
        'payment_not_in_current_dictionary': 'payment_type NOT IN (0,1,2,3,4,5,6)',
        'flag_not_YN': "store_and_fwd_flag NOT IN ('Y','N')",
        'pickup_not_in_lookup': 'PULocationID IS NOT NULL AND PULocationID NOT IN (SELECT LocationID FROM zones)',
        'dropoff_not_in_lookup': 'DOLocationID IS NOT NULL AND DOLocationID NOT IN (SELECT LocationID FROM zones)',
        'pickup_special_264_265': 'PULocationID IN (264,265)',
        'dropoff_special_264_265': 'DOLocationID IN (264,265)',
    }
    # Arithmetic reconciliation is a diagnostic, not an enforced fare rule.
    components = [x for x in money if x in cols and x != 'total_amount']
    residual = 'total_amount - (' + ' + '.join(ident(x) for x in components) + ')'
    rules['amount_residual_over_001'] = 'abs(' + residual + ') > 0.010001'
    rules['amount_residual_over_001_complete'] = '(' + ' AND '.join(ident(x) + ' IS NOT NULL' for x in components + ['total_amount']) + ')'
    critical = ['tpep_pickup_datetime IS NULL', 'tpep_dropoff_datetime IS NULL', 'duration_minutes <= 0', 'trip_distance < 0', 'fare_amount < 0', 'total_amount < 0', 'total_amount IS NULL', rules['pickup_not_in_lookup'], rules['dropoff_not_in_lookup'], rules['pickup_outside_selected_years']]
    rules['critical_review_union'] = ' OR '.join('(' + x + ')' for x in critical)
    aggs = ['count(*) AS rows', 'min(tpep_pickup_datetime) AS min_pickup', 'max(tpep_pickup_datetime) AS max_pickup', 'min(tpep_dropoff_datetime) AS min_dropoff', 'max(tpep_dropoff_datetime) AS max_dropoff', 'sum(total_amount) AS raw_total_amount', 'sum(passenger_count) AS raw_passenger_count', 'avg(trip_distance) AS mean_distance', 'median(trip_distance) AS median_distance', 'avg(duration_minutes) AS mean_duration_minutes', 'median(duration_minutes) AS median_duration_minutes']
    aggs += [f'count(*) FILTER (WHERE {ident(x)} IS NULL) AS {ident("null_"+x)}' for x in cols]
    aggs += [f'count(*) FILTER (WHERE {expr}) AS {ident("rule_"+name)}' for name, expr in rules.items()]
    res = query('SELECT ' + ','.join(aggs) + ' FROM trips')[0]
    n = res['rows']
    assert n == meta['num_rows']
    monthly.append({'file_month': month, **{k: v for k, v in res.items() if not k.startswith(('null_', 'rule_'))}})
    for x in cols:
        nulls.append({'file_month': month, 'column': x, 'rows': n, 'null_count': res['null_' + x], 'null_pct': 100 * res['null_' + x] / n})
    for name, expr in rules.items():
        rules_out.append({'file_month': month, 'rule': name, 'count': res['rule_' + name], 'rows': n, 'pct': 100 * res['rule_' + name] / n, 'expression': expr})
    # GROUPING SETS reads the selected categorical fields once.
    sets = ','.join('(' + ident(x) + ')' for x in cats)
    select = ','.join(ident(x) for x in cats)
    grouped = query('SELECT ' + select + ', grouping_id(' + select + ') AS gid, count(*) AS n FROM trips GROUP BY GROUPING SETS (' + sets + ')')
    for row in grouped:
        idx = next(i for i in range(len(cats)) if not (row['gid'] & (1 << (len(cats) - i - 1))))
        categorical.append({'file_month': month, 'column': cats[idx], 'value': '<NULL>' if row[cats[idx]] is None else str(row[cats[idx]]), 'count': row['n']})
    nums = [x for x,t,*_ in desc if t not in ('VARCHAR', 'TIMESTAMP', 'TIMESTAMP_NS') and x not in cats]
    expressions=[]
    for i,x in enumerate(nums+['duration_minutes']):
        z=ident(x)
        for stat,expr in {'min':f'min({z})','max':f'max({z})','mean':f'avg({z})','stddev':f'stddev_pop({z})','p01':f'quantile_cont({z},0.01)','q1':f'quantile_cont({z},0.25)','median':f'median({z})','q3':f'quantile_cont({z},0.75)','p99':f'quantile_cont({z},0.99)','nonfinite':f'count(*) FILTER (WHERE {z} IS NOT NULL AND NOT isfinite({z}))'}.items():
            expressions.append(f'{expr} AS c{i}_{stat}')
    nr=query('SELECT '+','.join(expressions)+' FROM trips')[0]
    for i,x in enumerate(nums+['duration_minutes']):
        d={k.removeprefix(f'c{i}_'):v for k,v in nr.items() if k.startswith(f'c{i}_')}
        low=d['q1']-1.5*(d['q3']-d['q1']); high=d['q3']+1.5*(d['q3']-d['q1'])
        count=query(f'SELECT count(*) AS n FROM trips WHERE {ident(x)} < {low} OR {ident(x)} > {high}')[0]['n']
        numeric.append({'file_month':month,'column':x,**d,'iqr_lower':low,'iqr_upper':high,'iqr_flagged':count})
    dup = query('SELECT count(*) AS groups, coalesce(sum(n-1),0) AS excess_rows, coalesce(sum(n),0) AS participating_rows FROM (SELECT '+','.join(ident(x) for x in cols)+', count(*) AS n FROM '+source+' GROUP BY '+','.join(ident(x) for x in cols)+' HAVING count(*)>1)')[0]
    duplicates.append({'file_month':month,**dup})
    for name in ['dropoff_before_pickup','pickup_outside_selected_years','distance_over_100mi_review','negative_total','amount_residual_over_001']:
        ex=query('SELECT VendorID,tpep_pickup_datetime,tpep_dropoff_datetime,PULocationID,DOLocationID,trip_distance,total_amount,duration_minutes FROM trips WHERE ('+rules[name]+') LIMIT 3')
        examples.extend({'file_month':month,'rule':name,**x} for x in ex)
    for fname, rows in [('file_inventory.csv',inventory),('schema_by_file.csv',schemas),('monthly_summary.csv',monthly),('null_profile.csv',nulls),('category_profile.csv',categorical),('numeric_profile.csv',numeric),('quality_rules.csv',rules_out),('duplicates_by_file.csv',duplicates),('anomaly_examples.csv',examples)]:
        write_csv(fname,rows)
    log(f'{month}: {n:,} rows, {len(cols)} columns, duplicates excess {dup["excess_rows"]:,}; {time.monotonic()-started:.1f}s')

log('Checking exact duplicates across all 24 files')
glob=(ROOT/'data/Yellow Taxi Trip Record Data/*/*.parquet').as_posix()
db.execute('CREATE VIEW all_trips AS SELECT * EXCLUDE(filename), regexp_extract(filename,\'([0-9]{4}-[0-9]{2})\\.parquet$\',1) AS file_month FROM read_parquet('+q(glob)+',union_by_name=true,filename=true)')
allcols=[x[0] for x in db.execute('DESCRIBE all_trips').fetchall() if x[0]!='file_month']
groupcols=','.join(ident(x) for x in allcols)
global_dup=query('SELECT count(*) AS groups, coalesce(sum(n-1),0) AS excess_rows, coalesce(sum(n),0) AS participating_rows, count(*) FILTER(WHERE files>1) AS cross_file_groups, coalesce(sum(n-1) FILTER(WHERE files>1),0) AS cross_file_group_excess FROM (SELECT '+groupcols+',count(*) AS n,count(DISTINCT file_month) AS files FROM all_trips GROUP BY '+groupcols+' HAVING count(*)>1)')[0]
write_csv('duplicates_global.csv',[global_dup])
log('Global duplicate check finished: '+str(global_dup))
# Potential business key is not a unique trip identifier.
key=['VendorID','tpep_pickup_datetime','tpep_dropoff_datetime','PULocationID','DOLocationID']
kg=','.join(ident(x) for x in key)
keydup=query('SELECT count(*) AS groups,coalesce(sum(n-1),0) AS excess_rows,coalesce(sum(n),0) AS participating_rows FROM (SELECT '+kg+',count(*) AS n FROM all_trips GROUP BY '+kg+' HAVING count(*)>1)')[0]
write_csv('candidate_key_duplicates.csv',[{'key':','.join(key),**keydup}])
log('Candidate key check finished')
write_csv('missingness_by_payment.csv',query('SELECT left(file_month,4) AS file_year,payment_type,count(*) AS rows,count(*) FILTER(WHERE passenger_count IS NULL) AS passenger_null,count(*) FILTER(WHERE RatecodeID IS NULL) AS ratecode_null,count(*) FILTER(WHERE store_and_fwd_flag IS NULL) AS flag_null FROM all_trips GROUP BY 1,2 ORDER BY 1,2'))
write_csv('pickup_calendar_coverage.csv',query("SELECT year(tpep_pickup_datetime) AS pickup_year, count(*) AS rows, count(DISTINCT CAST(tpep_pickup_datetime AS DATE)) AS distinct_days FROM all_trips GROUP BY 1 ORDER BY 1"))
write_csv('lookup_profile.csv',query('SELECT Borough,count(*) AS rows,count(DISTINCT LocationID) AS unique_ids FROM zones GROUP BY 1 ORDER BY 1'))
lookup_rows=query('SELECT * FROM zones ORDER BY LocationID')
lookup_stats={'rows':len(lookup_rows),'unique_ids':len(set(x['LocationID'] for x in lookup_rows)), 'null_by_column':{c:sum(x[c] is None for x in lookup_rows) for c in lookup_rows[0]},'blank_by_column':{c:sum(isinstance(x[c],str) and not x[c].strip() for x in lookup_rows) for c in lookup_rows[0]},'special_rows':[x for x in lookup_rows if x['LocationID'] in (264,265)]}
sfpath=ROOT/'data/Taxi Zones Boundary/taxi_zones/taxi_zones.shp'
reader=shapefile.Reader(str(sfpath))
fields=[x[0] for x in reader.fields[1:]]
boundary=[]
for sr in reader.iterShapeRecords():
    attrs=dict(zip(fields,sr.record))
    geom=shape(sr.shape.__geo_interface__)
    boundary.append({**attrs,'geometry_type':geom.geom_type,'empty':geom.is_empty,'valid':geom.is_valid,'validity_reason':explain_validity(geom),'part_count':len(sr.shape.parts),'vertex_count':len(sr.shape.points)})
write_csv('boundary_profile.csv',boundary)
shpids={x['LocationID'] for x in boundary}
lookupids={x['LocationID'] for x in lookup_rows}
crs=CRS.from_wkt(sfpath.with_suffix('.prj').read_text())
boundary_stats={'rows':len(boundary),'fields':fields,'dbf_fields':[list(x) for x in reader.fields[1:]],'shape_type':reader.shapeTypeName,'bbox':list(reader.bbox),'crs_name':crs.name,'epsg':crs.to_epsg(),'units':crs.axis_info[0].unit_name,'unique_location_ids':len(shpids),'invalid_geometries':sum(not x['valid'] for x in boundary),'empty_geometries':sum(x['empty'] for x in boundary),'lookup_without_geometry':sorted(lookupids-shpids),'geometry_without_lookup':sorted(shpids-lookupids),'null_by_field':{f:sum(x[f] is None for x in boundary) for f in fields}}
byid={x['LocationID']:x for x in lookup_rows}
boundary_stats['attribute_mismatches']=[{'LocationID':x['LocationID'],'shape_zone':x.get('zone'),'lookup_zone':byid[x['LocationID']]['Zone'],'shape_borough':x.get('borough'),'lookup_borough':byid[x['LocationID']]['Borough']} for x in boundary if x['LocationID'] in byid and (x.get('zone')!=byid[x['LocationID']]['Zone'] or x.get('borough')!=byid[x['LocationID']]['Borough'])]
write_csv('zone_mapping_coverage.csv',query('SELECT left(file_month,4) AS file_year,count(*) AS rows,count(*) FILTER(WHERE PULocationID NOT IN ('+','.join(map(str,shpids))+')) AS pickup_without_geometry,count(*) FILTER(WHERE DOLocationID NOT IN ('+','.join(map(str,shpids))+')) AS dropoff_without_geometry FROM all_trips GROUP BY 1 ORDER BY 1'))
verification=[]
for x in baseline:
    p=ROOT/x['path']; after=digest(p)
    verification.append({'path':x['path'],'before_sha256':x['sha256'],'after_sha256':after,'unchanged':after==x['sha256'] and p.stat().st_size==x['bytes']})
assert all(x['unchanged'] for x in verification)
write_csv('source_integrity_check.csv',verification)
summary={'run_utc':datetime.now(timezone.utc).isoformat(),'duration_seconds':time.monotonic()-all_start,'duckdb_version':duckdb.__version__,'rows':sum(x['rows'] for x in monthly),'source_bytes':sum(x['bytes'] for x in baseline),'parquet_bytes':sum(x['bytes'] for x in inventory),'files':len(files),'source_files':len(baseline),'global_duplicates':global_dup,'candidate_key_duplicates':keydup,'lookup':lookup_stats,'boundary':boundary_stats,'all_sources_unchanged':True,'sampling':'none; all rows scanned; exact quantile_cont and exact GROUP BY duplicate comparisons; anomaly examples limited to 3 per rule and file'}
(OUT/'run_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
log('COMPLETE: '+str(summary['rows'])+' rows; '+str(round(summary['duration_seconds'],1))+' seconds')
