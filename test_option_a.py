"""Integration checks use private local snapshots, never a live database."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import SE
from report_io import load_reports
from streamlit.testing.v1 import AppTest


class SchemaTests(unittest.TestCase):
    def test_actual_analysis_exports_match_ui_contract(self):
        tables = {name: pd.DataFrame(columns=list(columns.values()))
                  for name, (_, columns) in SE.MYSQL_COLUMNS.items()}
        results = SE.analyze(SE.validate_tables(tables))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'exports'
            SE.export_results(results, output, 'synthetic-empty')
            self.assertEqual(len(load_reports(output)), 14)


@unittest.skipUnless((ROOT / 'exports').exists(), 'Requires a local exports snapshot')
class OptionATests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copy2(ROOT / 'UI.py', self.root / 'UI.py')
        shutil.copytree(ROOT / 'exports', self.root / 'exports')
        self.exports = self.root / 'exports'
        manifest = json.loads((self.exports / 'manifest.json').read_text(encoding='utf-8-sig'))
        self.results = {title: pd.read_csv(self.exports / name) for title, name in manifest['reports'].items()}

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.exports.iterdir() if p.is_file()}

    def test_export_validation_and_write_failures_preserve_snapshot(self):
        before = self.snapshot()
        with self.assertRaises(ValueError):
            SE.export_results({'Overall sales': pd.DataFrame({'wrong': [1]})}, self.exports, 'mysql')
        self.assertEqual(before, self.snapshot())
        with patch.object(pd.DataFrame, 'to_csv', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                SE.export_results(self.results, self.exports, 'mysql')
        self.assertEqual(before, self.snapshot())
        original = Path.rename
        def fail_promotion(path, target):
            if path.name == 'new':
                raise OSError('promotion failed')
            return original(path, target)
        with patch.object(Path, 'rename', fail_promotion):
            with self.assertRaises(OSError):
                SE.export_results(self.results, self.exports, 'mysql')
        self.assertEqual(before, self.snapshot())
        SE.export_results(self.results, self.exports, 'mysql')
        self.assertEqual(len(load_reports(self.exports)), 14)
        self.assertEqual(json.loads((self.exports / 'manifest.json').read_text())['source'], 'mysql')

    def test_ui_offline_filters_and_refresh(self):
        with patch.object(SE, 'get_analysis', return_value=self.results) as fetch:
            app = AppTest.from_file(str(self.root / 'UI.py')).run()
            self.assertEqual(len(app.exception), 0)
            for option in app.sidebar.selectbox[0].options:
                app.sidebar.selectbox[0].select(option).run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(len(app.error), 0)
            for currency in app.sidebar.selectbox[1].options:
                app.sidebar.selectbox[1].select(currency).run()
                self.assertEqual(len(app.exception), 0)
            app.sidebar.button[1].click().run()
            fetch.assert_not_called()
            app.text_input(key='mysql_password').input('synthetic-test-password').run()
            app.sidebar.button[0].click().run()
            fetch.assert_called_once()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.error), 0)
            self.assertEqual(json.loads((self.exports / 'manifest.json').read_text())['source'], 'mysql')
            before = self.snapshot()
            fetch.side_effect = RuntimeError('private details must not be displayed')
            app.sidebar.button[0].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(before, self.snapshot())
            self.assertTrue(app.error)
            self.assertNotIn('private details', app.error[0].value)

    def test_refresh_bootstraps_missing_snapshot(self):
        shutil.rmtree(self.exports)
        with patch.object(SE, 'get_analysis', return_value=self.results):
            app = AppTest.from_file(str(self.root / 'UI.py')).run()
            self.assertTrue(app.error)
            app.text_input(key='mysql_password').input('synthetic-test-password').run()
            app.sidebar.button[0].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.error), 0)
            self.assertEqual(len(load_reports(self.exports)), 14)


if __name__ == '__main__':
    unittest.main()
