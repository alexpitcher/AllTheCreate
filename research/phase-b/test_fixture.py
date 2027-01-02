import json
import pathlib
import tempfile
import unittest
import zipfile

import fixture


class FixtureTest(unittest.TestCase):
    def test_alias_parent_variant_and_sound(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            mods = root / 'mods'
            mods.mkdir()
            with zipfile.ZipFile(mods / 'example.jar', 'w') as jar:
                for path, data in {
                    'assets/example/models/block/base.json': {'textures': {'all': 'example:old'}},
                    'assets/example/models/item/child.json': {'parent': 'example:block/base'},
                    'assets/example/blockstates/example.json': {'variants': {
                        'facing=west': {'model': 'example:block/base', 'y': 90},
                        'facing=east': {'model': 'example:block/base', 'y': 270},
                        'facing=north': {'model': 'example:block/base'},
                        'facing=south': {'model': 'example:block/base'}}},
                    'assets/example/sounds.json': {'alarm': {'sounds': ['example:missing']}, 'quiet': {'sounds': []}},
                }.items():
                    jar.writestr(path, json.dumps(data))
            files = {
                'packs/assets/minecraft/atlases/blocks.json': {'sources': [{'type': 'minecraft:single', 'resource': 'example:new', 'sprite': 'example:old'}]},
                'packs/assets/example/sounds.json': {'alarm': {'sounds': ['example:working']}, 'quiet': {'sounds': []}},
            }
            for path, data in files.items():
                p = root / path
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(data))
            report = fixture.generate(root, mods, root / 'out', {'files': list(files), 'base': 'test', 'remapped_blocks': []})
            self.assertEqual(len(report['block_pages'][0]['cases']), 3)
            self.assertEqual(report['item_pages'][0]['items'], ['example:child'])
            self.assertEqual(report['audio'][0]['status'], 'changed')
            self.assertNotIn('function', report['audio'][1])
            self.assertTrue((root / 'out/data/atcphaseb/function/audio/example/alarm.mcfunction').is_file())
            with self.assertRaises(ValueError):
                fixture.generate(root, mods, root / 'out', {'files': [], 'base': 'test', 'remapped_blocks': []})


if __name__ == '__main__':
    unittest.main()
