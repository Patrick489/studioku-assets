"""Reopen the real .blend files extracted from the delivered ordinary ZIP set."""
import bpy,json,hashlib,numpy as np,struct
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];MAIN=Path(bpy.data.filepath);DEST=MAIN.parents[1];R=json.load(open(ROOT/'evidence/portable_native_parts.json'));A=json.load(open(ROOT/'evidence/portable_authoring.json'));M=json.load(open(ROOT/'manifest.json'));runtime='native_runtime' in MAIN.parts;errors=[];libs=[];imgs=[]
for ids in [bpy.data.materials,bpy.data.meshes,bpy.data.objects,bpy.data.images,bpy.data.collections]:
 for d in ids:
  if d.is_missing:errors.append({'missing_datablock':d.name,'type':type(d).__name__})
for lib in bpy.data.libraries:
 path=Path(bpy.path.abspath(lib.filepath)).resolve();row={'path':lib.filepath,'exists':path.exists(),'inside_relocated_root':path.is_relative_to(DEST.resolve()),'relative':lib.filepath.startswith('//')};libs.append(row)
 if not all([row['exists'],row['inside_relocated_root'],row['relative']]):errors.append({'library':row})
known={Path(x['path']).name:x for x in R['images']+A['external_images']};checked={}
for im in bpy.data.images:
 if im.type!='IMAGE':continue
 path=Path(bpy.path.abspath(im.filepath,library=im.library)).resolve();row={'name':im.name,'path':str(path.relative_to(DEST)) if path.is_relative_to(DEST) else str(path),'inside_relocated_root':path.is_relative_to(DEST),'exists':path.exists(),'packed':bool(im.packed_file),'color_space':im.colorspace_settings.name};imgs.append(row)
 if not row['exists'] or not row['inside_relocated_root']:errors.append({'image':row});continue
 if path not in checked:checked[path]=hashlib.sha256(path.read_bytes()).hexdigest()
 k=known.get(path.name)
 if not k or checked[path]!=k['sha256']:errors.append({'image_byte_mismatch':row})
# Full authored component data are preserved exactly in the external-texture copy.
def geom_hash():
 h=hashlib.sha256()
 for m in sorted(bpy.data.meshes,key=lambda x:x.name):
  h.update(m.name.encode());a=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',a);h.update(a.tobytes());ix=np.empty(len(m.loops),np.int32);m.loops.foreach_get('vertex_index',ix);h.update(ix.tobytes())
  for u in m.uv_layers:
   a=np.empty(len(u.data)*2,np.float32);u.data.foreach_get('uv',a);h.update(a.tobytes())
 for o in sorted(bpy.data.objects,key=lambda x:x.name):h.update(o.name.encode());h.update(np.array(o.matrix_basis,dtype=np.float64).tobytes())
 return h.hexdigest()
obs=[o for o in bpy.context.view_layer.objects if o.type=='MESH'];tris=0;pts=[]
for o in obs:o.data.calc_loop_triangles();tris+=len(o.data.loop_triangles);pts.extend(o.matrix_world@Vector(p) for p in o.bound_box)
extra={}
if runtime:
 if len(obs)!=R['expected_default_meshes'] or tris!=R['expected_default_triangles']:errors.append({'default_counts':[len(obs),tris],'expected':[R['expected_default_meshes'],R['expected_default_triangles']]})
 bounds=[]
 for e in M['entries']:
  if not e['recommended_default']:continue
  c=next(c for c in bpy.context.scene.collection.children if c.name==e['collection']);ps=[o.matrix_world@Vector(p) for o in c.objects if o.type=='MESH' for p in o.bound_box];b=[[min(p[i] for p in ps) for i in range(3)],[max(p[i] for p in ps) for i in range(3)]];err=max(abs(b[i][j]-e['bounds_blender_zup'][i][j]) for i in range(2) for j in range(3));bounds.append({'id':e['id'],'bounds':b,'max_error_m':err})
  if err>.0001:errors.append({'partition_bounds':e['id'],'error_m':err})
 extra['partition_bounds']=bounds
else:
 gh=geom_hash();extra['geometry_uv_object_transform_sha256']=gh
 if gh!=A['geometry_uv_object_transform_sha256_before_and_after']:errors.append({'authoring_geometry_changed':gh})
 if len(bpy.data.objects)!=A['object_count'] or len(bpy.data.meshes)!=A['mesh_datablocks']:errors.append({'authoring_ID_counts':[len(bpy.data.objects),len(bpy.data.meshes)]})
rep={'schema':'sunward.actual-zip-native-reopen.v1','kind':'linked_runtime' if runtime else 'editable_authoring','file':str(MAIN),'relocated_root':str(DEST),'file_sha256':hashlib.sha256(MAIN.read_bytes()).hexdigest(),'view_layer_mesh_objects_including_hidden':len(obs),'view_layer_triangles_including_hidden':tris,'count_scope':'Runtime default collections only; authoring includes hidden objects/LOD candidates and is not a rendered budget.','library_count':len(libs),'libraries':libs,'image_datablocks':len(imgs),'unique_external_image_files':len(checked),'images':imgs,'missing_datablock_test':True,'errors':errors,'pass':not errors,**extra};out=ROOT/'evidence'/('portable_runtime_zip_reopen.json' if runtime else 'portable_authoring_zip_reopen.json');out.write_text(json.dumps(rep,indent=2));print('PORTABLE_NATIVE_ZIP_REOPEN',rep['kind'],len(obs),tris,'ERRORS',len(errors),flush=True)
if errors:raise RuntimeError(str(errors[:10]))
