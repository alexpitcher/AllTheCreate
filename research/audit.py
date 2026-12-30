"""Read CurseForge metadata and pack manifests without executing pack contents."""
import io,json,os,pathlib,sys,zipfile,hashlib
sys.path.insert(0,'tools')
from curseforge import api,fetch
key=os.environ['CURSEFORGE_API_KEY']
def get(path):return api(path,key)
def emit(tag,data):print(tag,json.dumps(data,separators=(',',':')),flush=True)
seen=set()
def inspect(p):
 i=p['id']
 if i in seen:return
 seen.add(i)
 files=get(f'mods/{i}/files?gameVersion=1.21.1&modLoaderType=6&pageSize=50')
 files=[f for f in files if f['fileName'].endswith('.jar') and not f['fileName'].endswith(('-sources.jar','-javadoc.jar'))]
 if not files:return emit('Unavailable',p['slug'])
 f=next((f for f in files if f['releaseType']==1),files[0])
 deps=[d['modId'] for d in f['dependencies'] if d['relationType']==3]
 emit('Pin',[p['slug'],i,f['id'],f['fileName'],deps,bool(f.get('downloadUrl')),next((x['value'] for x in f['hashes'] if x['algo']==1),None)])
 for d in deps:
  if d not in seen:inspect(get(f'mods/{d}'))
for slug in ['all-of-create-aeronautics','create-mega-aeronautics-edition']+[x['url'].split('/')[-1] for x in json.load(open('catalogue.json')) if 'curseforge.com' in x['url']]:
 try:
  p=get('mods/search?gameId=432&slug='+slug)[0]
  if p['classId']==4471:
   files=get(f"mods/{p['id']}/files?gameVersion=1.21.1&pageSize=30")
   f=next(f for f in files if not f.get('isServerPack') and f.get('downloadUrl'))
   data=fetch(f['downloadUrl'],key).read()
   assert hashlib.sha1(data).hexdigest()==next(h['value'] for h in f['hashes'] if h['algo']==1)
   manifest=json.loads(zipfile.ZipFile(io.BytesIO(data)).read('manifest.json'))
   emit('Pack',[slug,f['id'],manifest['minecraft'],[[x['projectID'],x['fileID']] for x in manifest['files']]])
   for j in range(0,len(manifest['files']),80):
    import urllib.request
    req=urllib.request.Request('https://api.curseforge.com/v1/mods',data=json.dumps({'modIds':[x['projectID'] for x in manifest['files'][j:j+80]]}).encode(),headers={'x-api-key':key,'Content-Type':'application/json'})
    from curseforge import NoRedirect
    emit('Projects',[[m['id'],m['slug']] for m in json.load(urllib.request.build_opener(NoRedirect()).open(req,timeout=60))['data']])
  else:inspect(p)
 except Exception as e:emit('Problem',[slug,type(e).__name__,str(e)[:120]])

# Audit additional gameplay projects from both pack manifests, including
# competing versions of the MineColonies expansion dependencies.
import csv
for row in csv.DictReader(open('research/upstream.csv')):
 if row['project'].isdigit() and row['slug'] in {
  'create-extra-gauges','create-factory-controller','create-kart','create-stock-market',
  'create-kinetic-grip','create-springs','create-frostworks','create-aeronautics-covers',
  'create-fluidlogistic','create-mechanical-confection','create-tracks','create-new-furnitures'
 }:
  try:inspect(get('mods/'+row['project']))
  except Exception as e:emit('Problem',[row['slug'],type(e).__name__])
for i in (1580789,1772166,1904234):
 for f in get(f'mods/{i}/files?gameVersion=1.21.1&modLoaderType=6&pageSize=12'):
  emit('Option',[i,f['id'],f['fileName'],[d['modId'] for d in f['dependencies'] if d['relationType']==3],bool(f.get('downloadUrl')),next((x['value'] for x in f['hashes'] if x['algo']==1),None)])
