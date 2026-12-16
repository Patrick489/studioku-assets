import bpy,bmesh,json
from pathlib import Path
r=Path(__file__).resolve().parents[1];out=[]
for a in json.load(open(r/'exports/export_manifest.json')):
 if a['level']!='Collision':continue
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(r/a['path']))
 for o in bpy.context.scene.objects:
  if o.type!='MESH':continue
  bm=bmesh.new();bm.from_mesh(o.data);v=bm.calc_volume(signed=True);out.append({'id':a['id'],'mesh':o.name,'signed_volume':v,'boundary_edges':sum(e.is_boundary for e in bm.edges)});bm.free()
(r/'exports/collision_normal_audit.json').write_text(json.dumps(out,indent=2));print('VOLUME',len(out),'negative',sum(a['signed_volume']<0 for a in out))
