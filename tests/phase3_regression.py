"""Run with python tests/phase3_regression.py. Uses a temporary warehouse only."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'etl/python'))
import run_phase3_etl as etl
from utils.etl_helpers import get_db_path, open_duckdb
from data_exporters import export_parquet_for_powerbi as exporter


def sql(name):
    return (ROOT / name).read_text(encoding='utf8')


class Regression(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        shutil.copytree(ROOT / 'sql', self.root / 'sql')
        env = patch.dict(os.environ, PROJECT_ROOT=str(self.root), SOURCE_TRIPS_DIR=str(self.root),
                         DUCKDB_DATABASE_PATH='db/test.duckdb', DUCKDB_TEMP_DIR='spill',
                         SAMPLE_MONTHS='', SAMPLE_ROW_LIMIT='', SCOPE_START_DATE='2024-01-01',
                         SCOPE_END_DATE='2026-01-01', EXPORT_PARQUET_DIR='exports')
        env.start()
        self.addCleanup(env.stop)
        self.assertIn(self.root, get_db_path().parents)
        self.file = self.root / 'yellow_tripdata_2024-01.parquet'
        with duckdb.connect() as c:
            c.execute("""COPY (SELECT 1 VendorID, TIMESTAMP '2024-01-02 01:00:00' tpep_pickup_datetime,
                TIMESTAMP '2024-01-02 01:10:00' tpep_dropoff_datetime, 1 passenger_count, 2 trip_distance,
                1 RatecodeID, 'N' store_and_fwd_flag, 1 PULocationID, 2 DOLocationID, 1 payment_type,
                8 fare_amount, 0 extra, 0 mta_tax, 2 tip_amount, 0 tolls_amount, 0 improvement_surcharge,
                10+i total_amount, 0 congestion_surcharge, 0 Airport_fee FROM range(2) t(i)) TO ? (FORMAT PARQUET)""", [str(self.file)])
        etl.test_init(etl.init_duckdb())

    def load(self, expected=1):
        m = etl.get_lset_cet()
        self.assertEqual(m['pending_count'], expected)
        result = etl.load_stage_trips(m)
        etl.test_trips(result)
        self.assertEqual(result['files_processed'], expected)
        return result['stage_valid_rows']

    def test_versions_retry_audit(self):
        original = self.file.read_bytes()
        self.assertEqual(self.load(), 2)
        self.load(0)
        with duckdb.connect() as c:
            c.execute('COPY (SELECT * REPLACE(99 AS total_amount) FROM read_parquet($1) LIMIT 1) TO $2 (FORMAT PARQUET)', [str(self.file), str(self.root/'b.pq')])
        self.file.write_bytes((self.root/'b.pq').read_bytes())
        self.assertEqual(self.load(), 1)
        self.file.write_bytes(original)
        self.assertEqual(self.load(), 2)
        with open_duckdb() as c:
            wm = c.execute('SELECT * FROM etl.metadata ORDER BY 1').fetchall()
        stale = etl.get_lset_cet()
        stale['files'][0]['sha256'] = 'invalid'
        with self.assertRaisesRegex(RuntimeError, 'Source changed'):
            etl.load_stage_trips(stale)
        self.load(0)
        with open_duckdb() as c:
            self.assertEqual(c.execute('SELECT * FROM etl.metadata ORDER BY 1').fetchall(), wm)
            self.assertEqual(c.execute('SELECT sum(total_amount_usd) FROM stage.yellow_tripdata').fetchone()[0], 21)
            self.assertEqual(c.execute("SELECT count(*) FROM etl.batch_run WHERE status='FAILED'").fetchone()[0], 1)
            query = re.search(r'"etl_batch_run.parquet",\s*"""(.*?)"""', sql('etl/mage_taxi/data_exporters/export_parquet_for_powerbi.py'), re.S)[1].replace('wh.etl.', 'etl.')
            self.assertEqual(c.execute(f"SELECT sum(rows_read), sum(rows_read*is_current) FROM ({query}) WHERE status='SUCCESS'").fetchone(), (5, 2))
        shutil.copy(self.file, self.root/'yellow_tripdata_2024-02.parquet')
        self.assertEqual(self.load(), 4)
        with open_duckdb() as c:
            self.assertEqual(c.execute(sql('tests/reconciliation/audit_cross_file_duplicates.sql')).fetchone(), (2, 4))

    def test_lookup_boundary_versions(self):
        lookup = self.root/'lookup.csv'
        shape = self.root/'zones.shp'
        for ext in ['.shp', '.dbf', '.shx']:
            shape.with_suffix(ext).write_bytes(b'A')
        rows = [dict(location_id=i, zone_name='Zone', borough='NYC', shape_leng=1,
                     shape_area=1, geometry_geojson='{}') for i in range(1, 264)]
        reader = 'data_loaders.load_stage_zones_and_boundary.read_shapefile_wgs84_features'
        with patch.dict(os.environ, SOURCE_ZONE_LOOKUP=str(lookup), SOURCE_ZONE_BOUNDARY=str(shape)), \
                patch(reader, return_value=(rows, {})):
            for version, skip in [('A', False), ('A', True), ('B', False), ('A', False)]:
                lookup.write_text('LocationID,Borough,Zone,service_zone\n'+''.join(
                    f'{i},NYC,{version},Taxi\n' for i in range(1, 266)))
                self.assertEqual(etl.load_stage_zones_and_boundary()['skipped_incremental'], skip)
            for version in [b'B', b'A']:
                shape.with_suffix('.dbf').write_bytes(version)
                self.assertFalse(etl.load_stage_zones_and_boundary()['skipped_incremental'])
            lookup.write_text('LocationID,Borough,Zone,service_zone\n1,NYC,X,Taxi\n')
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                etl.load_stage_zones_and_boundary()
            with open_duckdb() as c:
                self.assertEqual(c.execute('SELECT count(*), max(zone) FROM stage.taxi_zone_lookup').fetchone(), (265, 'A'))

    def test_sample_and_config(self):
        full = get_db_path()
        with patch.dict(os.environ, SAMPLE_ROW_LIMIT='1'):
            self.assertNotEqual(full, get_db_path())
            etl.init_duckdb()
            self.assertEqual(self.load(), 1)
        self.assertEqual(self.load(), 2)
        with open_duckdb() as c:
            c.execute("UPDATE etl.dq_rules SET threshold_value=0 WHERE rule_code='A01_SPEED_OVER_80_MPH'")
        self.load()
        with open_duckdb() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM stage.yellow_tripdata WHERE quality_flags LIKE '%speed_over_0_mph%'").fetchone()[0], 2)
            c.execute("UPDATE etl.dq_rules SET is_enabled=false WHERE rule_code='A01_SPEED_OVER_80_MPH'")
        etl.test_init(etl.init_duckdb())
        self.load()
        with open_duckdb() as c:
            self.assertEqual(c.execute('SELECT count(quality_flags) FROM stage.yellow_tripdata').fetchone()[0], 0)
        with patch.dict(os.environ, SCOPE_END_DATE='2024-12-01'):
            self.load()

    def test_mage_exec_without_file(self):
        """Mage runs exec(content, results): no __file__ and only the block's own decorators."""
        blocks = [p for d in ('custom', 'data_loaders', 'transformers', 'data_exporters')
                  for p in sorted((ROOT / 'etl/mage_taxi' / d).glob('*.py')) if p.name != '__init__.py']
        self.assertEqual(len(blocks), 9)
        with patch.dict(os.environ, PROJECT_ROOT=str(ROOT)):
            for path in blocks:
                with self.subTest(path.name):
                    names = ('custom', 'data_loader', 'transformer', 'data_exporter', 'test')
                    scope = {name: (lambda fn: fn) for name in names}
                    exec(path.read_text(encoding='utf8'), scope)
                    self.assertEqual(scope['_MAGE_ROOT'], ROOT / 'etl/mage_taxi')

    def test_out_of_scope_file_stops_pipeline(self):
        shutil.copy(self.file, self.root / 'yellow_tripdata_2026-01.parquet')
        with self.assertRaisesRegex(ValueError, 'outside scope.*2026-01'):
            etl.get_lset_cet()
        with patch.dict(os.environ, SCOPE_END_DATE='2026-02-01'):
            self.assertEqual(etl.get_lset_cet()['file_count'], 2)

    def test_rule_action_and_extreme_total(self):
        with duckdb.connect() as c:
            c.execute("""COPY (SELECT * REPLACE(CASE WHEN total_amount=10 THEN 863380 ELSE 10 END AS total_amount)
                FROM read_parquet($1)) TO $2 (FORMAT PARQUET)""", [str(self.file), str(self.root/'x.pq')])
        shutil.move(self.root/'x.pq', self.file)
        self.assertEqual(self.load(), 2)
        with open_duckdb() as c:
            self.assertEqual(c.execute("SELECT total_amount_usd FROM stage.yellow_tripdata WHERE quality_flags='extreme_total'").fetchall(), [(863380.0,)])
            c.execute("UPDATE etl.dq_rules SET action='REJECT', severity_level=5 WHERE rule_code='F04_EXTREME_TOTAL'")
        self.assertEqual(self.load(), 1)
        with open_duckdb() as c:
            self.assertEqual(c.execute('SELECT quarantine_reason FROM stage.quarantine_tripdata').fetchall(), [('extreme_total',)])
            self.assertEqual(c.execute("SELECT action, affected_rows FROM etl.dq_audit_log WHERE rule_code='F04_EXTREME_TOTAL'").fetchall(), [('REJECT', 1)])
            c.execute("INSERT INTO etl.dq_rules VALUES ('X99','x','A',1,'SUSPECT',NULL,'x',TRUE,now())")
        with self.assertRaisesRegex(ValueError, 'X99'):
            etl.load_stage_trips(etl.get_lset_cet())

    def test_dds_gate_catches_wrong_keys_and_flags(self):
        self.load()
        with open_duckdb() as c:
            c.execute("INSERT INTO stage.taxi_zone_lookup(location_id,borough,zone,service_zone) SELECT i,'NYC','Z'||i,'Taxi' FROM range(1,266) t(i)")
        gate = sql('tests/data-quality/verify_dds_integrity.sql')
        def failed():
            with open_duckdb() as c:
                rows = c.execute(gate).fetchall()
            self.assertEqual(len(rows), 26)
            return {r[0] for r in rows if r[3] != 'PASS'}
        with patch.dict(os.environ, DBT_PROFILES_DIR=str(ROOT / 'etl/dbt_taxi')):
            etl.test_dims(etl.run_dbt_dds_dims())
            etl.test_fact(etl.run_dbt_dds_fact())
        self.assertEqual(failed(), set())
        mutations = {
            'is_tip_eligible=false, is_speed_eligible=false, is_valid_for_kpi=false': {'T04.1', 'T04.2', 'T04.3'},
            'PickupDateKey=-1': {'T06.1'},
            'DropoffLocationKey=PickupLocationKey, PickupTimeKey=0': {'T06.3', 'T06.6'},
            'VendorKey=-1, RateCodeKey=-1, PassengerGroupKey=-1': {'T06.7', 'T06.9', 'T06.10'},
        }
        for change, expected in mutations.items():
            with self.subTest(change):
                with open_duckdb() as c:
                    c.execute('CREATE OR REPLACE TABLE dds.backup AS SELECT * FROM dds.Fact_Taxi_Trip')
                    c.execute(f'UPDATE dds.Fact_Taxi_Trip SET {change}')
                self.assertEqual(failed(), expected)
                with open_duckdb() as c:
                    c.execute('DELETE FROM dds.Fact_Taxi_Trip; INSERT INTO dds.Fact_Taxi_Trip SELECT * FROM dds.backup')

    def test_ai_rejects_partial_and_stale(self):
        with duckdb.connect() as c:
            c.execute("COPY (SELECT DATE '2024-01-01' full_date) TO ? (FORMAT PARQUET)", [str(self.root/'agg_revenue_daily_borough_vendor.parquet')])
        with self.assertRaisesRegex(RuntimeError, 'coverage'):
            exporter._refresh_ai(self.root)
        dest = self.root/'exports/ai_executive_summary.parquet'
        dest.parent.mkdir()
        dest.write_bytes(b'old')
        with patch.object(exporter, '_build_exports', side_effect=RuntimeError('AI failed')):
            with self.assertRaisesRegex(RuntimeError, 'AI failed'):
                exporter.export_parquet_for_powerbi()
        self.assertEqual(dest.read_bytes(), b'old')
        exporter.test_output(dict(status='SAMPLE', ai_status='SKIPPED', exported_files=[None]*20))

    def test_cube_and_both_gates(self):
        self.load()
        def render(path):
            text = sql(path).replace("{{ source('stage', 'yellow_tripdata') }}", 'stage.yellow_tripdata')
            text = re.sub(r'{{ config.*?}}', '', text)
            return re.sub(r"{{ ref\('([^']+)'\) }}", lambda m: ('dds.' if m[1].startswith(('dim_', 'fact_')) else 'olap.')+m[1], text)
        with open_duckdb() as c:
            c.execute("""CREATE TABLE dds.fact_taxi_trip AS SELECT *, 1 PickupDateKey, 1 DropoffDateKey, 1 PickupTimeKey, 1 DropoffTimeKey FROM stage.yellow_tripdata;
                CREATE TABLE dds.dim_date AS SELECT 1 DateKey, 2024 AS year, 1 AS quarter, 1 AS month, DATE '2024-01-02' FullDate, 2 DayOfWeekISO, 'Tue' DayName, false IsWeekend;
                CREATE TABLE dds.dim_time AS SELECT 1 TimeKey, 'Night' TimeOfDay, 1 AS hour;
                CREATE VIEW olap.cube_trip_revenue AS SELECT 2 trip_count, 21 total_amount_sum, 'All' date_level, 'All' location_level, 'ALL' vendor_abbr, 'ALL' payment_type_name;
                CREATE VIEW olap.agg_revenue_daily_borough_vendor AS SELECT * FROM olap.cube_trip_revenue;
                CREATE VIEW olap.agg_revenue_location_vendor_hourly AS SELECT 2 trip_count;
                CREATE VIEW olap.agg_routes_monthly AS SELECT 2 route_trip_count;
                CREATE VIEW olap.cube_passenger_rate AS SELECT 2 trip_count, 'All' date_level, 'ALL' pickup_borough, 'ALL' passenger_group_name, 'ALL' rate_code_name, 'ALL' trip_distance_bucket;
                CREATE VIEW olap.agg_zone_spatial AS SELECT 2 pickup_count;""")
            c.execute('CREATE TABLE olap.cube_pickup_dropoff_time AS '+render('etl/dbt_taxi/models/olap/cube_pickup_dropoff_time.sql'))
            gate = sql('tests/reconciliation/reconcile_staging_to_dds.sql')
            dbt = render('etl/dbt_taxi/tests/assert_staging_dds_olap_reconcile.sql')
            rows = c.execute(gate).fetchall()
            self.assertEqual(len(rows), 16)
            self.assertTrue(all(r[-1]=='PASS' for r in rows))
            self.assertFalse(c.execute(dbt).fetchall())
            c.execute("UPDATE olap.cube_pickup_dropoff_time SET event_count=0 WHERE event_role='Pickup' AND grouping_id=255")
            c.execute("DELETE FROM olap.cube_pickup_dropoff_time WHERE event_role='Dropoff' AND grouping_id=255")
            self.assertEqual({r[0] for r in c.execute(gate).fetchall() if r[-1]=='FAIL'}, {'R15','R16'})
            self.assertEqual({r[0] for r in c.execute(dbt).fetchall()}, {'R15','R16'})


if __name__ == '__main__':
    unittest.main(verbosity=2)
