"""Build and exercise the cross-provider profile, without redistributing binaries."""
import argparse, concurrent.futures, copy, json, pathlib
import pack, curseforge

ROOT = pack.ROOT


def records():
    rows = pack.read_json(ROOT / 'combined.json')
    versions = {r['project']: r['version'] for r in rows}
    overrides = pack.read_json(ROOT / 'trials.json')
    used = {}
    check = copy.deepcopy(rows)
    for r in check:
        for dep in r['dependencies']:
            target = dep['project_id']
            if dep['dependency_type'] != 'required' or not dep['version_id'] or dep['version_id'] == versions.get(target):
                continue
            k = r['version'] + '/' + dep['version_id']
            if target not in versions or overrides.get(k) != versions[target]:
                raise ValueError(f"Unreviewed pin conflict for {r['slug']}: {dep}")
            used[k] = versions[target]
            print('Trial substitution', r['slug'], k, used[k])
            dep['version_id'] = versions[target]
    if used != overrides:
        raise ValueError('Stale trial substitutions')
    manifest = pack.read_json(ROOT / 'manifest.json')
    pack.validate(manifest, manifest['profiles']['exploration'], check)
    return rows


def fetch(r):
    pack.fetch(r, output / r['filename'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('step', choices=['validate', 'public', 'curseforge', 'client'])
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / '.combined/mods')
    args = parser.parse_args()
    output = args.output
    rows = records()
    extras = pack.read_json(ROOT / 'extras.json')
    print('Modrinth entries:', len(rows))
    if args.step == 'public':
        if output.exists() and any(output.glob('*.jar')):
            raise SystemExit('Use an empty directory')
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            list(pool.map(fetch, [r for r in rows if r['server'] != 'unsupported']))
        for r in extras['github']:
            curseforge.install_file(output / curseforge.check_filename(r['filename']), r['url'], r['sha256'], 'sha256')
    if args.step == 'curseforge':
        aliases = {328085:'create',419699:'architectury-api',388172:'geckolib',676721:'create-aeronautics',
                   382216:'blueprint',1601871:'create-coasters-simulated',968398:'copycats',1312371:'sable',
                   889722:'numismatics',309927:'curios',1398383:'create-bits-n-bobs',242818:'codechicken-lib',455508:'iris',351264:'kotlin-for-forge'}
        provided = {i for i,s in aliases.items() if any(r['slug']==s and (r['server']=='unsupported' or (output/r['filename']).is_file()) for r in rows)}
        curseforge.install(output, None, extras['files'], provided, extras['overrides'])
    if args.step == 'client':
        # Turn a copy of the server's mods folder into the client's.
        for r in pack.read_json(ROOT / 'curseforge.json')['server_only']:
            (output / r['filename']).unlink()
        for r in rows:
            if r['client'] == 'unsupported':
                (output / r['filename']).unlink(missing_ok=True)
            elif not (output / r['filename']).exists():
                fetch(r)
        print('Client jars:', len(list(output.glob('*.jar'))))
