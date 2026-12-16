import bpy,bmesh,json,hashlib
from pathlib import Path
r=Path(__file__).resolve().parents[1];cat=json.load(open(r/'production/candidate_catalog.json'));out=r/'delivery_sources';out.mkdir(exist_ok=True);report=[]
def visual_sig():
 h=hashlib.sha256()
 for o in sorted(bpy.data.objects,key=lambda x:x.name):
  if o.type!='MESH' or o.name.startswith(('COL_','UCX_')):continue
  h.update(o.name.encode());h.update(str([(tuple(v.co)) for v in o.data.vertices]).encode());h.update(str([tuple(p.vertices) for p in o.data.polygons]).encode())
 return h.hexdigest()
for family in sorted({a['family'] for a in cat['assets']}):
 src=next(a['source_blend'] for a in cat['assets'] if a['family']==family);bpy.ops.wm.open_mainfile(filepath=str(r/src));before=visual_sig();fix=[]
 for o in bpy.data.objects:
  if o.type!='MESH' or not o.name.startswith(('COL_','UCX_')):continue
  o.data=o.data.copy();bm=bmesh.new();bm.from_mesh(o.data);v0=bm.calc_volume(signed=True);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
  if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
  v1=bm.calc_volume(signed=True);bm.to_mesh(o.data);bm.free();o.data.update();fix.append({'object':o.name,'signed_volume_before':v0,'signed_volume_after':v1})
 after=visual_sig();assert before==after
 path=out/(family+'_library.blend');bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
 report.append({'family':family,'original_source':src,'delivery_source':str(path.relative_to(r)),'visual_geometry_unchanged':True,'visual_geometry_hash':after,'collision_normal_changes':fix,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size})
(out/'source_preparation_report.json').write_text(json.dumps(report,indent=2))
print('DELIVERY_SOURCES_COMPLETE',len(report))
