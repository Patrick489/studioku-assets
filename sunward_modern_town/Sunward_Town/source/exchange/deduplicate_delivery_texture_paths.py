import bpy,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'portable_exchange';R=json.load(open(ROOT/'evidence/portable_native_parts.json'));A=json.load(open(ROOT/'evidence/portable_authoring.json'));changes=[]
files=[OUT/x['path'] for x in R['parts']]+[OUT/A['portable_path']]
for p in files:
 bpy.ops.wm.open_mainfile(filepath=str(p));changed=[]
 for im in bpy.data.images:
  if im.packed_file or im.library:continue
  old=Path(bpy.path.abspath(im.filepath));new=OUT/'textures'/old.name
  if new.exists() and old.resolve()!=new.resolve():
   assert hashlib.sha256(new.read_bytes()).hexdigest()==hashlib.sha256(old.read_bytes()).hexdigest();im.filepath=bpy.path.relpath(str(new),start=str(p.parent));changed.append(im.name)
 if changed:
  bpy.ops.wm.save_as_mainfile(filepath=str(p),compress=True);changes.append({'file':str(p.relative_to(OUT)),'images_redirected_to_identical_shared_bytes':len(changed)})
for x in R['parts']:
 p=OUT/x['path'];x['bytes']=p.stat().st_size;x['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
for rows in [R['images'],A['external_images']]:
 for im in rows:
  candidate=OUT/'textures'/Path(im['path']).name
  if candidate.exists():im['path']=str(candidate.relative_to(OUT))
p=OUT/A['portable_path'];A['portable_bytes']=p.stat().st_size;A['portable_sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
(ROOT/'evidence/portable_native_parts.json').write_text(json.dumps(R,indent=2));(ROOT/'evidence/portable_authoring.json').write_text(json.dumps(A,indent=2));(ROOT/'evidence/delivery_shared_texture_paths.json').write_text(json.dumps({'changes':changes,'method':'Reuse only byte-identical files already supplied for glTF; no colour-space or pixels changed. Native-only images remain separately included.'},indent=2));print('SHARED_TEXTURE_PATHS_COMPLETE',len(changes),flush=True)
