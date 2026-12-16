"""Ordinary independent ZIP archives, each below 20,000,000 bytes; shared Sunward_Town root."""
from pathlib import Path
import json,hashlib,zipfile,sys
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT.parents[1];P=ROOT/'portable_exchange';OUT=PROJECT/'production/town_exchange_delivery';OUT.mkdir(exist_ok=True);LIMIT=20000000;TARGET=19500000
M=json.load(open(P/'portable_manifest.json'));R=json.load(open(ROOT/'evidence/portable_native_parts.json'));A=json.load(open(ROOT/'evidence/portable_authoring.json'));groups={};cost={}
for x in M['files']:
 path=x['path'];category='Default_GLB' if '/districts/' in path or '/world/' in path else 'Collision_GLB' if '/collision/' in path else 'Optional_LOD_GLB';groups.setdefault(category,[]).append(path);cost[path]=x.get('portable_single_file_zip_deflate_6_bytes',x.get('single_file_zip_deflate_6_bytes'))
 # Some converted rows record a second explicit portable measurement.
 if x.get('storage_mode')=='external_images_lossless':
  for k in ['portable_zip_bytes','portable_single_file_zip_deflate_6_bytes','portable_zip_deflate_6_bytes']:
   if k in x:cost[path]=x[k]
for x in M['textures']:
 path=x.get('path') or x.get('file');groups.setdefault('Shared_Textures',[]).append(path);cost[path]=(P/path).stat().st_size+1024
for row in R['parts']:groups.setdefault('Runtime_Libraries',[]).append(row['path']);cost[row['path']]=row['bytes']+1024
groups['Runtime_Libraries'].append('native_runtime/Sunward_Town_Open_Me.blend');cost['native_runtime/Sunward_Town_Open_Me.blend']=(P/'native_runtime/Sunward_Town_Open_Me.blend').stat().st_size+1024
groups['Editable_Authoring']=[A['portable_path']];cost[A['portable_path']]=A['portable_bytes']+1024
for path in sorted({x['path'] for x in A['external_images']+R['images']}):
 if path.startswith('native_textures/'):
  groups.setdefault('Shared_Textures',[]).append(path);cost[path]=(P/path).stat().st_size+1024
# Reuse authoritative measurement cache where fields above are absent/oversized. This is only a packing estimate; every completed ZIP is measured.
for cat,paths in groups.items():
 for path in paths:
  if cost[path] is None or cost[path]>=LIMIT:
   import io
   b=io.BytesIO()
   with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:z.write(P/path,'Sunward_Town/'+path)
   cost[path]=len(b.getvalue())
  assert cost[path]<LIMIT,(path,cost[path])
packs=[]
for category,paths in groups.items():
 bins=[]
 for path in sorted(set(paths),key=lambda x:cost[x],reverse=True):
  for group in bins:
   if sum(cost[x]+512 for x in group)+cost[path]+512<TARGET:group.append(path);break
  else:bins.append([path])
 for i,paths in enumerate(bins,1):
  fp=OUT/f'Sunward_Town_{category}_{i:02d}_v01.zip'
  with zipfile.ZipFile(fp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   for path in sorted(paths):z.write(P/path,'Sunward_Town/'+path)
  assert fp.stat().st_size<LIMIT,(fp,fp.stat().st_size)
  with zipfile.ZipFile(fp) as z:assert z.testzip() is None
  pack={'filename':fp.name,'category':category,'bytes':fp.stat().st_size,'sha256':hashlib.sha256(fp.read_bytes()).hexdigest(),'paths':sorted(paths)};packs.append(pack);print('SMALL_ZIP',fp.name,fp.stat().st_size,flush=True)
report={'schema':'sunward.standard-zip-delivery.v1','root':'Sunward_Town','byte_limit_exclusive':LIMIT,'packaging':'Ordinary independent ZIPs, not binary split volumes. Extract chosen packages into the same empty directory. Native and GLB files depend on Shared_Textures packages.','packages':packs,'metadata_package_pending':True}
(OUT/'PACKAGE_INDEX.json').write_text(json.dumps(report,indent=2));(ROOT/'evidence/small_package_index.json').write_text(json.dumps(report,indent=2));print('SMALL_PACKAGE_COMPLETE',len(packs),sum(x['bytes'] for x in packs),flush=True)
