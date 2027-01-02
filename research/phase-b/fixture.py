"""Generate a manually invoked Phase B data pack for a disposable 1.21.1 client world.
No dependency beyond Python; never copies textures, models or audio from jars.
"""
import argparse
import json
import pathlib
import re
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ASSET = re.compile(r'^assets/([^/]+)/(models|blockstates)/(.+)\.json$')


def rid(value):
    return value if ':' in value else 'minecraft:' + value


def refs(value, key):
    if isinstance(value, dict):
        for k, v in value.items():
            if k == key and isinstance(v, str) and not v.startswith('#'):
                yield rid(v)
            yield from refs(v, key)
    elif isinstance(value, list):
        for v in value:
            yield from refs(v, key)


def scan(mods):
    assets, sounds, broken, audio_files = {}, {}, [], set()
    for jar in sorted(mods.glob('*.jar')):
        if jar.name.startswith('atccompat-'):
            continue
        with zipfile.ZipFile(jar) as z:
            for path in z.namelist():
                if a := re.fullmatch(r'assets/([^/]+)/sounds/(.+)\.ogg', path):
                    audio_files.add(f'{a[1]}:{a[2]}')
                m = ASSET.fullmatch(path)
                s = re.fullmatch(r'assets/([^/]+)/sounds\.json', path)
                if not (m or s):
                    continue
                try:
                    data = json.loads(z.read(path))
                except (ValueError, UnicodeError):
                    broken.append(f'{jar.name}:{path}')
                    continue
                if m:
                    ns, kind, name = m.groups()
                    assets[kind, f'{ns}:{name}'] = data
                else:
                    for event, definition in (data.items() if isinstance(data, dict) else []):
                        sounds[f'{s[1]}:{event}'] = definition
    return assets, sounds, broken, audio_files


def pack_function(root, name, lines):
    p = root / 'data/atcphaseb/function' / (name + '.mcfunction')
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def generate(repo, mods, out, inventory):
    if out.exists():
        raise ValueError('Refusing to overwrite an existing output directory')
    assets, upstream_sounds, broken, audio_files = scan(mods)
    patched_models, patched_blocks, aliases, sounds = set(), set(), {}, {}
    for path in inventory['files']:
        relative = 'assets/' + path.rsplit('/assets/', 1)[1]
        d = json.loads((repo / path).read_text(encoding='utf-8'))
        if m := ASSET.fullmatch(relative):
            ns, kind, name = m.groups()
            resource = f'{ns}:{name}'
            assets[kind, resource] = d
            (patched_models if kind == 'models' else patched_blocks).add(resource)
        elif relative.endswith('/atlases/blocks.json'):
            for source in d.get('sources', []):
                if source.get('type') == 'minecraft:single':
                    target = source.get('sprite', source['resource'])
                    aliases[rid(target)] = rid(source['resource'])
        elif relative.endswith('/sounds.json'):
            ns = relative.split('/')[1]
            sounds.update({f'{ns}:{k}': v for k, v in d.items()})
    patched_blocks.update(inventory['remapped_blocks'])
    # Follow parent chains and explicit texture references, then find blockstate/item roots.
    impacted = set(patched_models)
    model_parents = {}
    for (kind, mid), data in assets.items():
        if kind != 'models' or not isinstance(data, dict):
            continue
        model_parents[mid] = set(refs(data, 'parent')) | set(refs(data, 'model'))
        textures = data.get('textures', {})
        if isinstance(textures, dict) and any(rid(t) in aliases for t in textures.values()
               if isinstance(t, str) and not t.startswith('#')):
            impacted.add(mid)
    changed = True
    while changed:
        before = len(impacted)
        impacted.update(mid for mid, parents in model_parents.items() if parents & impacted)
        changed = len(impacted) != before
    blocks, unresolved = {}, []
    for (kind, bid), data in sorted(assets.items()):
        if kind != 'blockstates' or not isinstance(data, dict):
            continue
        if bid not in patched_blocks and not (set(refs(data, 'model')) & impacted):
            continue
        variants = data.get('variants', {})
        if not variants:
            blocks[bid] = ['']
            unresolved.append({'block': bid, 'reason': 'multipart or custom loader: exercise connected/animated states in game'})
        else:
            # Identical variant payloads don't merit 1000 identical screenshots.
            # Preserve each distinct model/rotation and record the full variant map.
            groups = {}
            for state, model in sorted(variants.items()):
                groups.setdefault(json.dumps(model, sort_keys=True), state)
            blocks[bid] = sorted(groups.values())
    for bid in sorted(patched_blocks - blocks.keys()):
        blocks[bid] = ['']
        unresolved.append({'block': bid, 'reason': 'no parseable blockstate in installed jars: inspect registry/remap'})
    # The particle-only coin models are not the renderer; test all materials and
    # representative counts and directions. Real stacks still need hand placement.
    coins = 'create_currency_shops:coin_pile'
    if coins in blocks:
        blocks[coins] = [f'coin_type={metal},coins={count},facing={facing}'
                         for metal in ('copper', 'iron', 'zinc', 'brass', 'gold', 'netherite')
                         for count, facing in ((1, 'north'), (9, 'west'), (32, 'south'), (16, 'east'))]
    # Custom renderers can vary even when every blockstate points to
    # the same baked base model. Do not collapse those properties.
    for bid in sorted(blocks):
        variants=assets.get(('blockstates',bid),{}).get('variants',{})
        if not variants:continue
        if bid == 'simulatedcoasters:coaster_track_material':
            selected={}
            for key in sorted(variants):
                values=dict(p.split('=',1) for p in key.split(','))
                if values.get('waterlogged')=='false':
                    selected.setdefault((values.get('shape'),values.get('turn')),key)
            blocks[bid]=sorted(selected.values())
        elif any('blaze=' in k for k in variants):
            selected={}
            for key in sorted(variants):
                if 'blaze=' in key:
                    values=dict(p.split('=',1) for p in key.split(','))
                    selected.setdefault(values.get('blaze'),key)
            blocks[bid]=sorted(set(blocks[bid])|set(selected.values()))
        elif bid=='dndecor:text_plate':
            selected={}
            for key in sorted(variants):
                values=dict(p.split('=',1) for p in key.split(','))
                if values.get('waterlogged')=='true':selected.setdefault(values.get('face'),key)
            blocks[bid]=sorted(set(blocks[bid])|set(selected.values()))
    # The original visual report also called out these texture-load failures,
    # which are metadata overrides rather than blockstate/model JSONs.
    for (kind,bid),data in assets.items():
        if kind!='blockstates':continue
        if bid.startswith('minecolonies:') and 'cartographer' in bid:
            blocks.setdefault(bid,[''])
        elif bid=='createnetherindustry:thick_soul_syrup':
            blocks[bid]=['level=0','level=3','level=7']
    items = sorted(mid.replace(':item/', ':', 1) for mid in impacted if ':item/' in mid
                   and '/' not in mid.split(':item/', 1)[1])
    out.mkdir(parents=True)
    (out / 'pack.mcmeta').write_text(json.dumps({'pack': {'pack_format': 48, 'description': 'ATC Phase B disposable fixture'}}) + '\n')
    target_names=('simulatedcoasters:','minecolonies:','createnetherindustry:thick_soul_syrup','create_currency_shops:coin_pile','create_better_motors:heavy_connector','create_extra_casing:rgb_copper_encased_fluid_pipe','dndecor:text_plate','dndecor:industrial','dndecor:large_industrial','dndesires:','createfirefightingadd:pipeline_turbine','create_stats:induction','powergrid:basin_heater')
    block_cases = [(bid,state) for bid,states in sorted(blocks.items()) if bid.startswith(target_names) or any('blaze=' in st for st in states) for state in states]
    # One of every material/assembly of each CBC component, without repeating
    # all six orientations already covered by the full fixture.
    for bid,states in sorted(blocks.items()):
        if bid.startswith('cbc_at:'):
            groups={}
            for state in states:
                props=dict(p.split('=',1) for p in state.split(',') if '=' in p)
                if 'facing' not in props or props['facing'] in ('north','up'):
                    groups.setdefault((props.get('assembled'),props.get('facing')),state)
            block_cases.extend((bid,st) for st in groups.values())
    pages = []
    for start in range(0, len(block_cases), 16):
        name = f'visual/page_{start // 16:03}'
        # Reuse a single bounded stage; the operator must stand at the stated
        # coordinates in a fresh world before invoking the page.
        lines = ['fill -2 99 -2 15 105 15 minecraft:air',
                 'fill -2 99 -2 15 99 15 minecraft:smooth_stone',
                 'time set noon', 'weather clear']
        for j, (bid, state) in enumerate(block_cases[start:start + 16]):
            x, z = (j % 4) * 4, (j // 4) * 4
            spec = bid + (f'[{state}]' if state else '')
            lines.append(f'setblock {x} 100 {z} {spec}')
        lines += ['tp @s 6 108 -5 0 50']
        pack_function(out, name, lines)
        verify = []
        for j, (bid, state) in enumerate(block_cases[start:start + 16]):
            x, z = (j % 4) * 4, (j // 4) * 4
            spec = bid + (f'[{state}]' if state else '')
            verify.append(f'execute unless block {x} 100 {z} {spec} run tellraw @s ' + json.dumps({'text': f'FAILED/MUTATED: {spec} at {x} 100 {z}', 'color': 'red'}))
        pack_function(out, name + '_verify', verify)
        pages.append({'function': 'atcphaseb:' + name, 'verify': 'atcphaseb:' + name + '_verify', 'cases': block_cases[start:start + 16]})
    item_pages = []
    for start in range(0, len(items), 9):
        name = f'items/page_{start // 9:03}'
        group = items[start:start + 9]
        # Do not clear the inventory; replace only the documented hotbar slots.
        pack_function(out, name, [f'item replace entity @s hotbar.{j} with {item}' for j, item in enumerate(group)])
        item_pages.append({'function': 'atcphaseb:' + name, 'items': group})
    audio = []
    effective_sounds = upstream_sounds | sounds

    def sound_refs(event, visited=frozenset()):
        if event in visited:
            return [{'ref': event, 'status': 'event cycle'}]
        if event.startswith('minecraft:'):
            return [{'ref': event, 'status': 'vanilla assets not scanned'}]
        if event not in effective_sounds:
            return [{'ref': event, 'status': 'event not in scanned jars'}]
        found = []
        for sample in effective_sounds[event].get('sounds', []):
            name = rid(sample if isinstance(sample, str) else sample['name'])
            if isinstance(sample, dict) and sample.get('type') == 'event':
                found.extend(sound_refs(name, visited | {event}))
            else:
                found.append({'ref': name, 'status': 'present in jar' if name in audio_files
                              else 'vanilla assets not scanned' if name.startswith('minecraft:')
                              else 'file not in scanned jars'})
        return found

    for event, definition in sorted(sounds.items()):
        original = upstream_sounds.get(event)
        status = 'new' if original is None else 'unchanged' if original == definition else 'changed'
        row = {'event': event, 'status': status, 'before': original, 'after': definition, 'references': sound_refs(event)}
        # Music isn't part of the reported broken cues. Do not play it; retain its
        # metadata for the audit and avoid conflating intentional silence with failures.
        if status != 'unchanged' and event not in ('createbionics:waltz_2', 'createbionics:fugue_7'):
            name = 'audio/' + event.replace(':', '/').replace('.', '_')
            pack_function(out, name, [f'stopsound @s master', f'playsound {event} master @s ~ ~ ~ 0.2 1 0'])
            row['function'] = 'atcphaseb:' + name
        audio.append(row)
    # Metadata only: no raw assets/audio. All cases are unverified until the actual
    # client renders or plays them, including IDs that may be unregistered.
    map_consumers=[]
    for jar in sorted(mods.glob('*.jar')):
        with zipfile.ZipFile(jar) as z:
            for path in z.namelist():
                if (path.startswith('assets/') and path.endswith('.json') and '/atlases/' in path):
                    if b'map_icons' in z.read(path):
                        map_consumers.append(f'{jar.name}:{path}')
    report = {'map_icon_atlas_consumers':map_consumers,'base': inventory['base'], 'repaired_files': inventory['files'],
              'aliases': aliases, 'impacted_models': sorted(impacted),
              'block_pages': pages, 'item_pages': item_pages, 'audio': audio,
              'unresolved': unresolved, 'unparseable_repaired_assets': [b for b in broken if any(b.endswith('/' + p.rsplit('/assets/', 1)[1]) for p in inventory['files'])]}
    (out / 'cases.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mods', type=pathlib.Path, required=True)
    p.add_argument('--output', type=pathlib.Path, required=True)
    p.add_argument('--repo', type=pathlib.Path, default=HERE.parents[1])
    a = p.parse_args()
    if not a.mods.is_dir() or not list(a.mods.glob('*.jar')):
        p.error('Provide the already installed full-pack client mods directory')
    report = generate(a.repo, a.mods, a.output, json.loads((HERE / 'inventory.json').read_text()))
    print(f"Generated {len(report['block_pages'])} block pages, {len(report['item_pages'])} item pages and {len(report['audio'])} sound audit rows. See cases.json. Runtime evidence still required.")


if __name__ == '__main__':
    main()
