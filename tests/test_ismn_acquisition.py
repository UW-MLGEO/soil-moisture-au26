"""ISMN acquisition: raw archives, approval, resumable caches and immutable storage.

Run from the repository root: pixi run test
All fixtures are synthetic; no credentials, network or existing datasets.
"""

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch
import zipfile

from botocore.exceptions import ClientError
import requests

from fixtures import HTTPResponse, MemoryStore

from sm_drydown.ingest.ismn import Page, load_config, overlaps, request_payload
from sm_drydown.ingest.ismn_extract import extract_zip, expand_exports
from sm_drydown.ingest.ismn_workflow import make_plan, require_approval, row_key, submit_exports
from sm_drydown.utils.files import ObjectStore, download, sha256, write_json


def selection():
    return {'start': '2002-07-04', 'end': '2025-12-31',
            'requested_variables': ['soil_moisture', 'precipitation'],
            'provider_options': {'format': 'own', 'fill_nan': False, 'g_flag_only': False,
                                 'depth_range_cm': [0, 300], 'climates': ['Temperate'],
                                 'landcovers': ['Crop land']}, 'stations': [
        {'network': 'TEST', 'station_id': 3, 'soil_moisture_sensors': [
            {'timeseries_id': 4, 'depth_from': 0.05, 'depth_to': 0.05},
            {'timeseries_id': 5, 'depth_from': None, 'depth_to': None},
            {'timeseries_id': 6, 'depth_from': 3.0, 'depth_to': 3.0}]}]}


class ISMNTests(unittest.TestCase):

    def test_content_encoding_length_is_not_confused_with_decoded_body_length(self):
        session = MagicMock()
        response = session.get.return_value.__enter__.return_value
        response.headers = {'Content-Encoding': 'gzip', 'Content-Length': '10'}
        response.iter_content.return_value = iter([b'decoded provider resource'])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'resource.txt'
            download(session, 'https://example.test/resource.txt', path)
            self.assertEqual(path.read_bytes(), b'decoded provider resource')

    def test_interrupted_stream_restarts_from_zero_then_validates_zip(self):
        content = io.BytesIO()
        with zipfile.ZipFile(content, 'w') as z:
            z.writestr('station_sm.stm', b'original observations')
        body = content.getvalue()
        def interrupted():
            yield body[:20]
            raise requests.ConnectionError('reset')
        session = MagicMock()
        response = session.get.return_value.__enter__.return_value
        response.iter_content.side_effect = [interrupted(), iter([body])]
        response.headers = {'Content-Length': str(len(body))}
        with tempfile.TemporaryDirectory() as folder, patch('sm_drydown.utils.files.time.sleep'):
            path = Path(folder)/'raw.zip'
            meta = download(session, 'https://example.test/raw.zip', path, archive=True)
            self.assertEqual(session.get.call_count, 2)
            self.assertEqual(path.read_bytes(), body)
            self.assertEqual(meta['sha256'], sha256(path))

    def test_stream_retry_is_bounded_and_never_publishes_partial_bytes(self):
        session = MagicMock()
        response = session.get.return_value.__enter__.return_value
        response.iter_content.side_effect = requests.Timeout('interrupted')
        with tempfile.TemporaryDirectory() as folder, patch('sm_drydown.utils.files.time.sleep'):
            path = Path(folder)/'raw.zip'
            with self.assertRaises(requests.Timeout):
                download(session, 'https://example.test/raw.zip', path, archive=True)
            self.assertEqual(session.get.call_count, 3)
            self.assertFalse(path.exists())
            self.assertFalse(path.with_name(path.name+'.provenance.json').exists())

    def test_soil_temperature_is_added_without_provider_masking_or_gap_filling(self):
        c = load_config('config/ismn_conus_sm_temperature.json')
        p = request_payload(c, 'ARM')
        self.assertEqual(p['variables'], 'Soil Moisture, Precipitation, Soil Temperature')
        self.assertFalse(p['fill_nan'])
        self.assertFalse(p['g_flag_only'])
        self.assertTrue(c['collection_id'].endswith('_sm_soil_temperature'))

    def test_extract_preserves_bytes_repairs_corruption_and_reuses_valid_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / 'network.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr('station/sm.stm', b'raw observation\r\n-9999 U\r\n')
                z.writestr('Readme.txt', b'provider metadata')
            destination = root / 'extracted'
            first = extract_zip(archive, destination)
            target = destination / 'station/sm.stm'
            timestamp = target.stat().st_mtime_ns
            self.assertEqual(extract_zip(archive, destination), first)
            self.assertEqual(target.stat().st_mtime_ns, timestamp)
            target.write_bytes(b'x' * target.stat().st_size)
            self.assertEqual(extract_zip(archive, destination), first)
            self.assertEqual(target.read_bytes(), b'raw observation\r\n-9999 U\r\n')

    def test_extract_rejects_traversal_before_writing_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / 'unsafe.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr('good.txt', b'ok')
                z.writestr('../escape.txt', b'bad')
            with self.assertRaises(ValueError):
                extract_zip(archive, root / 'extracted')
            self.assertFalse((root / 'extracted/good.txt').exists())
            self.assertFalse((root / 'escape.txt').exists())

    def test_expand_restores_raw_archive_and_only_uploads_separate_extracted_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'source.zip'
            with zipfile.ZipFile(source, 'w') as z:
                z.writestr('station/sm.stm', b'unchanged\n')
            config = root / 'selection.json'
            config.write_text(json.dumps({'collection_id': 'collection'}))
            store = Mock(prefix='scratch/project', bucket='gaia')
            store.client.head_object.return_value = {
                'ContentLength': source.stat().st_size, 'Metadata': {'sha256': sha256(source)}}
            store.client.download_file.side_effect = lambda bucket, key, path: Path(path).write_bytes(source.read_bytes())
            store.client.get_object.side_effect = ClientError({'Error': {'Code': 'NoSuchKey'}}, 'GetObject')
            first = expand_exports(store, config, root / 'cache', ['TEST'], workers=1)
            second = expand_exports(store, config, root / 'cache', ['TEST'], workers=1)
            self.assertEqual(first, second)
            self.assertEqual(first[0]['bytes'], 10)
            self.assertEqual(store.client.download_file.call_count, 1)
            self.assertEqual({c.args[1] for c in store.upload.call_args_list}, {
                'ismn/collection/extracted/TEST/station/sm.stm',
                'ismn/collection/extraction_provenance/TEST.json'})



    def test_dates_include_endpoints_and_reject_missing_or_reversed_spans(self):
        self.assertTrue(overlaps('2002-07-03', '2002-07-04', '2002-07-04', '2025-12-31'))
        self.assertTrue(overlaps('2025-12-31', '2026-01-01', '2002-07-04', '2025-12-31'))
        self.assertFalse(overlaps('2000-01-01', '2002-07-03', '2002-07-04', '2025-12-31'))
        self.assertFalse(overlaps(None, 'never', '2002-07-04', '2025-12-31'))
        with self.assertRaises(ValueError):
            overlaps('2025-01-02', '2025-01-01', '2002-07-04', '2025-12-31')

    def test_requests_keep_flags_gaps_all_sensors_and_precip(self):
        p = request_payload(selection(), 'TEST')
        self.assertEqual(p['variables'], 'Soil Moisture, Precipitation')
        self.assertFalse(p['fill_nan'])
        self.assertFalse(p['g_flag_only'])
        self.assertEqual(p['smTimeseriesList'], [4, 5, 6])
        self.assertEqual(float(p['depth_to']), 300)
        self.assertEqual(p['date_to'], '2025/12/31')
        self.assertEqual(p['format'], 'own')
        with self.assertRaises(ValueError):
            request_payload(selection(), 'UNKNOWN')

    def test_request_rows_keep_links_without_executing_html(self):
        p = Page('<table><tr><th>#</th></tr><tr><td>12</td><td>private user</td>'
                 '<td><a href="/download/12.zip">ZIP</a></td></tr></table>')
        self.assertEqual(p.rows[1]['cells'][0], '12')
        self.assertEqual(p.rows[1]['links'], ['/download/12.zip'])

    def test_standalone_config_preserves_unique_stations_and_sensor_depth(self):
        s = load_config('config/ismn_conus_sm_temperature.json')
        self.assertEqual(len(s['stations']), 1388)
        ids = [x['station_id'] for x in s['stations']]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(s['stations_without_sm_in_window']), 7)
        for station in s['stations']:
            for sensor in station['soil_moisture_sensors']:
                self.assertTrue(overlaps(sensor['start_date'], sensor['end_date'], s['start'], s['end']))
                self.assertIn('depth_from', sensor)
                self.assertIn('depth_to', sensor)

    def test_config_controls_variables_and_provider_filters(self):
        s = selection()
        s['requested_variables'] = ['soil_moisture']
        s['provider_options']['climates'] = ['Cold']
        p = request_payload(s, 'TEST')
        self.assertEqual(p['variables'], 'Soil Moisture')
        self.assertEqual(p['climates'], 'Cold')
        self.assertEqual(p['landcovers'], 'Crop land')

    def test_plan_and_approval_are_independent_of_repo_and_credentials(self):
        config = Path('config/ismn_conus_sm_temperature.json').resolve()
        script = Path('scripts/ingest/pull_ismn.py').resolve()
        with tempfile.TemporaryDirectory() as folder:
            # Run from an empty directory: only the supplied JSON is available.
            plan = subprocess.run([sys.executable, str(script), 'plan', '--config', str(config),
                                   '--cache-dir', folder], cwd=folder, capture_output=True, text=True)
            self.assertEqual(plan.returncode, 0, plan.stderr)
            self.assertIn('no network requests made', plan.stdout)
            for action in ('submit', 'collect'):
                denied = subprocess.run([sys.executable, str(script), action, '--config', str(config),
                                         '--credentials', 'does-not-exist'], cwd=folder,
                                        capture_output=True, text=True)
                self.assertEqual(denied.returncode, 2)
                self.assertIn('Explicit approval is required', denied.stderr)
        plan = make_plan(config)
        with self.assertRaises(ValueError):
            require_approval(plan, 'wrong-hash')
        require_approval(plan, sha256(config))

    def test_config_rejects_qc_gap_filling_and_accidental_depth_exclusion(self):
        config = load_config('config/ismn_conus_sm_temperature.json')
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'config.json'
            for key in ('fill_nan', 'g_flag_only'):
                config['provider_options'][key] = True
                write_json(p, config)
                with self.assertRaisesRegex(ValueError, key):
                    load_config(p)
                config['provider_options'][key] = False
            config['provider_options']['depth_range_cm'] = [0, 1]
            write_json(p, config)
            with self.assertRaisesRegex(ValueError, 'exclude a selected sensor'):
                load_config(p)

    def test_changing_row_position_does_not_change_request_identity(self):
        before = {'cells': ['1', 'user', 'date', 'export.zip', '0%', 'queued']}
        after = {'cells': ['2', 'user', 'date', 'export.zip', '100%', 'done']}
        self.assertEqual(row_key(before), row_key(after))

    def test_submission_reuses_server_id_with_or_without_pending_filename(self):
        for request_id, filename in [(123, 'file.zip'), (456, None)]:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as folder:
                client = Mock()
                client.requests.side_effect = [[], [{
                    'cells': ['1', 'user', 'unique creation minute', filename or '', '6.2%', 'started'],
                    'links': []}]]
                client.submit.return_value = {'selection_id': request_id, 'state': 'Q'}
                submit_exports(client, selection(), folder, ['TEST'])
                state = json.loads((Path(folder)/'requests/TEST.json').read_text())
                self.assertEqual(state['status'], 'submitted')
                self.assertEqual(state['request_id'], str(request_id))
                self.assertEqual(state['archive_name'], filename)
                self.assertEqual(state['provider_created'], 'unique creation minute')
                submit_exports(client, selection(), folder, ['TEST'])
                self.assertEqual(client.submit.call_count, 1)

    def test_cache_reuses_valid_zip_and_refetches_corrupt_bytes(self):
        content = io.BytesIO()
        with zipfile.ZipFile(content, 'w') as z:
            z.writestr('station_sm.stm', b'original values and flags\n')
        session = MagicMock()
        response = session.get.return_value.__enter__.return_value
        response.iter_content.side_effect = lambda _: [content.getvalue()]
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'raw.zip'
            download(session, 'https://example.test/raw.zip', p, archive=True)
            download(session, 'https://example.test/raw.zip', p, archive=True)
            self.assertEqual(session.get.call_count, 1)
            self.assertEqual(p.read_bytes(), content.getvalue())
            p.write_bytes(b'corrupt')
            download(session, 'https://example.test/raw.zip', p, archive=True)
            self.assertEqual(session.get.call_count, 2)
            self.assertEqual(p.read_bytes(), content.getvalue())

    def test_bad_download_is_not_published(self):
        session = MagicMock()
        response = session.get.return_value.__enter__.return_value
        response.iter_content.return_value = [b'login page instead of ZIP']
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'raw.zip'
            with self.assertRaises(zipfile.BadZipFile):
                download(session, 'https://example.test/raw.zip', p, archive=True)
            self.assertFalse(p.exists())

    def test_interrupted_submission_is_not_repeated(self):
        client = Mock()
        client.requests.return_value = []
        client.submit.side_effect = TimeoutError('response lost')
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(TimeoutError):
                submit_exports(client, selection(), folder, ['TEST'])
            with self.assertRaisesRegex(ValueError, 'prior submission needs review'):
                submit_exports(client, selection(), folder, ['TEST'])
            self.assertEqual(client.submit.call_count, 1)

    def test_matching_upload_is_skipped_and_collision_is_rejected(self):
        store = ObjectStore.__new__(ObjectStore)
        store.bucket, store.prefix, store.client = 'gaia', 'scratch/test', Mock()
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'data.json'; write_json(p, {'raw': True})
            store.client.head_object.return_value = {
                'ContentLength': p.stat().st_size, 'Metadata': {'sha256': sha256(p)}}
            store.upload(p, 'data.json')
            store.client.upload_file.assert_not_called()
            store.client.head_object.return_value['Metadata']['sha256'] = 'different'
            with self.assertRaisesRegex(ValueError, 'Refusing to overwrite'):
                store.upload(p, 'data.json')
            store.client.upload_file.assert_not_called()

    def test_upload_records_correct_media_type_for_raw_binary_and_metadata(self):
        store = ObjectStore.__new__(ObjectStore)
        store.bucket, store.prefix = 'gaia', 'scratch/test'
        with tempfile.TemporaryDirectory() as folder:
            for suffix, content_type in (
                ('.zip', 'application/zip'), ('.json', 'application/json'),
                ('.nc', 'application/x-netcdf'), ('.nc4', 'application/x-netcdf'),
                ('.bin', 'application/octet-stream'), ('.npz', 'application/octet-stream'),
            ):
                path = Path(folder) / ('raw' + suffix)
                path.write_bytes(b'unchanged source bytes')
                store.client = Mock()
                store.client.head_object.side_effect = [
                    ClientError({'Error': {'Code': '404'}}, 'HeadObject'),
                    {'ContentLength': path.stat().st_size, 'Metadata': {'sha256': sha256(path)}},
                ]
                store.upload(path, path.name)
                extra = store.client.upload_file.call_args.kwargs['ExtraArgs']
                self.assertEqual(extra['ContentType'], content_type)
                self.assertEqual(extra['Metadata']['sha256'], sha256(path))


if __name__ == '__main__':
    unittest.main()
