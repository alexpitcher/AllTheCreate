import json
import pathlib
import sys
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import combined


class CombinedTests(unittest.TestCase):
    def test_cross_provider_pins(self):
        with patch('builtins.print'):
            rows = combined.records()
        cf = json.loads((ROOT/'curseforge.json').read_text())
        extra = json.loads((ROOT/'extras.json').read_text())
        files = cf['files'] + extra['files']
        self.assertEqual(len(files), len({r['project'] for r in files}))
        all_files = rows + files + cf['server_only'] + extra['github']
        names = [r['filename'] for r in all_files]
        self.assertEqual(len(names), len(set(names)))
        for name in names:
            self.assertEqual(pathlib.PureWindowsPath(name).name, name)
            self.assertTrue(name.endswith('.jar'))
        for r in extra['files']:
            if 'sha1' not in r:
                self.assertIn(r['file'], (9254554,8761250))
                continue
            self.assertRegex(r['sha1'], '^[a-f0-9]{40}$')
        self.assertTrue({'create','create-infinite-railways','create-data-centers','create-dataforge'}
                        <= {r['slug'] for r in rows if r['server'] != 'unsupported'})
        self.assertTrue({'MineColonies','create-geothermal'} <= {r['name'] for r in files})
        self.assertEqual(['Colony Caretaker'], [r['name'] for r in cf['server_only']])

    def test_no_unreviewed_substitutions(self):
        read = combined.pack.read_json
        def change(path):
            data = read(path)
            if path.name == 'combined.json':
                data[0]['dependencies'].append(dict(project_id='LNytGWDc', version_id='unknown', dependency_type='required'))
            return data
        with patch.object(combined.pack, 'read_json', change):
            with self.assertRaisesRegex(ValueError, 'Unreviewed'):
                combined.records()
