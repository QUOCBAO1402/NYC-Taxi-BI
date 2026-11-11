"""Validate that phase 1 evidence reconciles and source bytes are unchanged."""
import csv,json,hashlib
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[2]
E=ROOT/'docs/reports/phase-01-profiling/evidence'
def read(name):return list(csv.DictReader((E/(name+'.csv')).open(encoding='utf-8-sig')))
checks=[]
def check(name,ok):
    checks.append({'check':name,'passed':bool(ok)})
    if not ok:raise AssertionError(name)
summary=json.loads((E/'run_summary.json').read_text(encoding='utf-8'))
monthly=read('monthly_summary'); inventory=read('file_inventory')
totals={x['file_month']:int(x['rows']) for x in monthly}
check('24 complete monthly files',set(totals)=={f'{y}-{m:02}' for y in (2024,2025) for m in range(1,13)})
check('Read counts match Parquet footer counts',all(totals[x['file_month']]==int(x['num_rows']) for x in inventory))
check('Total population reconciles',sum(totals.values())==summary['rows']==89892322)
counts=defaultdict(int)
for x in read('category_profile'):counts[(x['file_month'],x['column'])]+=int(x['count'])
check('Every categorical distribution reconciles to monthly population',all(v==totals[m] for (m,c),v in counts.items()) and len(counts)==24*7)
nulls=read('null_profile')
check('NULL rates have valid numerator and denominator',all(0<=int(x['null_count'])<=totals[x['file_month']] and abs(float(x['null_pct'])-100*int(x['null_count'])/totals[x['file_month']])<1e-9 for x in nulls))
check('Schema absent CBD in 2024 not counted as missing',not any(x['file_month'].startswith('2024') and x['column']=='cbd_congestion_fee' for x in nulls))
check('No nonfinite numeric values',all(int(x['nonfinite'])==0 for x in read('numeric_profile')))
check('Calendar days cover the selected years',len(read('pickup_daily_coverage'))==731)
check('Calendar population reconciles to file population',sum(int(x['rows']) for x in read('calendar_month_counts'))==summary['rows'])
dups=read('duplicates_by_file'); glob=read('duplicates_global')[0]
check('Exact duplicates reconciled across files',int(glob['excess_rows'])==sum(int(x['excess_rows']) for x in dups)==5 and int(glob['cross_file_groups'])==0)
check('Candidate key is not assumed unique',summary['candidate_key_duplicates']['excess_rows']>int(glob['excess_rows']))
check('Zone lookup keys unique',summary['lookup']['rows']==summary['lookup']['unique_ids']==265)
check('Boundary geometry checked and keys unique',summary['boundary']['rows']==summary['boundary']['unique_location_ids']==263 and summary['boundary']['invalid_geometries']==summary['boundary']['empty_geometries']==0)
check('Missing map coverage explicitly identified',summary['boundary']['lookup_without_geometry']==[264,265])
manifest=list(csv.DictReader((ROOT/'metadata/data-dictionary/source_manifest.csv').open(encoding='utf-8-sig')))
for x in manifest:
    h=hashlib.sha256()
    with (ROOT/x['path']).open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
    check('Source unchanged '+x['path'],h.hexdigest()==x['sha256'])
(E/'validation_checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'{len(checks)} checks passed; {len(manifest)} source files unchanged.')
