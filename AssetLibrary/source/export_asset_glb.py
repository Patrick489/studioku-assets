"""Run only after model-form approval is recorded. Export original candidate geometry, never preview stages."""
from pathlib import Path
import bpy,json,sys,time,bmesh,struct
from mathutils import Matrix
r=Path(__file__).resolve().parents[1]
gate=r/'evidence/model_form_approval.json'
assert gate.exists() and json.load(open(gate)).get('approved') is True,'Model-form review has not been approved'
cat=json.load(open(r/'production/candidate_catalog.json'))
out=r/'exports';out.mkdir(exist_ok=True);ONLY_COLLISION='--collision-only' in sys.argv
report=[a for a in json.load(open(out/'export_manifest.json')) if a['level']!='Collision'] if ONLY_COLLISION else []
normal_repairs=[]
def preserve_ior_glb(path, iors):
 data=path.read_bytes();chunks=[];off=12
 while off<len(data):
  size,kind=struct.unpack_from('<II',data,off);chunks.append((kind,data[off+8:off+8+size]));off+=8+size
 doc=json.loads(chunks[0][1]);changed=False
 for m in doc.get('materials',[]):
  ior=iors.get(m.get('name'))
  if ior is not None and abs(ior-1.5)>1e-7 and 'KHR_materials_unlit' not in m.get('extensions',{}):
   m.setdefault('extensions',{})['KHR_materials_ior']={'ior':ior};changed=True
 if not changed:return
 used=doc.setdefault('extensionsUsed',[])
 if 'KHR_materials_ior' not in used:used.append('KHR_materials_ior')
 raw=json.dumps(doc,separators=(',',':')).encode();raw+=b' '*((-len(raw))%4);chunks[0]=(0x4E4F534A,raw)
 body=b''.join(struct.pack('<II',len(raw),kind)+raw for kind,raw in chunks)
 path.write_bytes(struct.pack('<4sII',b'glTF',2,12+len(body))+body)
def save_asset(a,objects,level,canonical_object=False):
 if not objects:return
 # Copy into a dedicated scene so source visibility and showcase offsets do not leak into deliverables.
 old=bpy.context.window.scene;sc=bpy.data.scenes.new('EXPORT_'+a['id']);bpy.context.window.scene=sc
 copies=[]
 for src in objects:
  if src.type!='MESH':continue
  o=src.copy();o.data=src.data.copy();sc.collection.objects.link(o);o.parent=None;o.hide_viewport=False;o.hide_render=False;o.hide_set(False)
  if canonical_object:o.location=(0,0,0)
  if level=='Collision':
   o.data.materials.clear();bm=bmesh.new();bm.from_mesh(o.data);before=bm.calc_volume(signed=True)
   bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
   if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
   after=bm.calc_volume(signed=True);bm.to_mesh(o.data);bm.free();o.data.update()
   normal_repairs.append({'id':a['id'],'mesh':src.name,'volume_before':before,'volume_after':after})
  copies.append(o)
 for o in copies:o.select_set(True)
 if not copies:
  bpy.context.window.scene=old;bpy.data.scenes.remove(sc);return
 bpy.context.view_layer.objects.active=copies[0]
 sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1
 path=out/level/(a['id']+'.glb');path.parent.mkdir(exist_ok=True)
 dg=bpy.context.evaluated_depsgraph_get();pts=[];tris=0
 for o in copies:
  ev=o.evaluated_get(dg);me=ev.to_mesh();me.calc_loop_triangles();tris+=len(me.loop_triangles)
  pts += [o.matrix_world@v.co for v in me.vertices];ev.to_mesh_clear()
 bounds=[[min(p[i] for p in pts) for i in range(3)],[max(p[i] for p in pts) for i in range(3)]]
 bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,use_active_scene=True,export_apply=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',export_animations=False,export_cameras=False,export_lights=False)
 iors={m.name:float(n.inputs['IOR'].default_value) for o in copies for m in o.data.materials if m and m.use_nodes for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'}
 preserve_ior_glb(path,iors)
 report.append({'id':a['id'],'level':level,'path':str(path.relative_to(r)),'source_blend':a['source_blend'],'source_objects':len(copies),'evaluated_triangles':tris,'bounds_blender_zup':bounds,'file_bytes':path.stat().st_size})
 bpy.context.window.scene=old
 for o in copies:bpy.data.objects.remove(o,do_unlink=True)
 bpy.data.scenes.remove(sc)
for source in sorted({a['source_blend'] for a in cat['assets']}):
 bpy.ops.wm.open_mainfile(filepath=str(r/source))
 for a in [x for x in cat['assets'] if x['source_blend']==source]:
  if 'collection' in a:
   objs=list(bpy.data.collections[a['collection']].all_objects);canonical=False
  else:objs=[bpy.data.objects[a['object']]];canonical=True
  if not ONLY_COLLISION:save_asset(a,objs,'LOD0',canonical)
  coll=bpy.data.collections.get('LOD1_'+a['id'])
  obj=bpy.data.objects.get('MT_'+a['id']+'_LOD1') or bpy.data.objects.get('LOD1_MT_'+a['id'])
  if coll and not ONLY_COLLISION:save_asset(a,list(coll.all_objects),'LOD1')
  elif obj and not ONLY_COLLISION:save_asset(a,[obj],'LOD1',True)
  cc=bpy.data.collections.get('COL_'+a['id'])
  if cc:save_asset(a,list(cc.all_objects),'Collision')
  elif a['family']=='nature':
   co=bpy.data.objects.get('COL_MT_'+a['id'])
   if co:save_asset(a,[co],'Collision',True)
  elif a['family']=='street_props':
   co=[o for o in bpy.data.objects if o.name.startswith('UCX_MT_'+a['id']+'_')]
   if co:save_asset(a,co,'Collision')
(r/'exports/export_manifest.json').write_text(json.dumps(report,indent=2))
(r/'exports/collision_normal_repairs.json').write_text(json.dumps(normal_repairs,indent=2))
print('EXPORT_FINISHED',len(report))
