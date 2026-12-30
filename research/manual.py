"""Stage an authorised local copy for a separate compatibility trial."""
import json,pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from curseforge import install_file
pin=json.loads(pathlib.Path(__file__).with_suffix('.json').read_text())
source=pathlib.Path('manual-mods')/pin['filename']
if not source.is_file():
    raise SystemExit(f"Obtain {pin['source']} and place the unmodified file in {source}")
install_file(pathlib.Path('.combined/mods')/pin['filename'],None,pin['sha1'],'sha1',local=source)
