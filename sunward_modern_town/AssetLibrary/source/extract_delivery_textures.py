import bpy,json,hashlib,re
from pathlib import Path
r=Path(__file__).resolve().parents[1];root=r/'delivery_sources';out=root/'textures';out.mkdir(exist_ok=True);rows=[]
for item in json.load(open(root/'source_preparation_report.json')):
 bpy.ops.wm.open_mainfile(filepath=str(r/item['delivery_source']))
 for im in bpy.data.images:
  if im.source!='FILE' or not im.packed_file:continue
  raw=bytes(im.packed_file.data);sha=hashlib.sha256(raw).hexdigest();name=sha[:16]+'.png' if raw.startswith(b'\x89PNG') else sha[:16]+'.bin';p=out/name
  if not p.exists():p.write_bytes(raw)
  rows.append({'family':item['family'],'blender_image':im.name,'original_name':Path(im.filepath).name,'colorspace':im.colorspace_settings.name,'size':list(im.size),'file':str(p.relative_to(root)),'sha256':sha,'bytes':len(raw)})
(root/'texture_catalog.json').write_text(json.dumps(rows,indent=2));print('TEXTURE_FILES',len({a['file'] for a in rows}),'REFERENCES',len(rows))
