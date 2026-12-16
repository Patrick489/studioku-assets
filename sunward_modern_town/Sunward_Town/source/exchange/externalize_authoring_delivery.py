import bpy,json,hashlib,numpy as np
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'portable_exchange';T=OUT/'native_textures';T.mkdir(exist_ok=True);D=OUT/'native_authoring';D.mkdir(exist_ok=True);S=bpy.context.scene
source=Path(bpy.data.filepath);source_sha=hashlib.sha256(source.read_bytes()).hexdigest();imgs=[]
def geom_hash():
 h=hashlib.sha256()
 for m in sorted(bpy.data.meshes,key=lambda x:x.name):
  h.update(m.name.encode());a=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',a);h.update(a.tobytes());ix=np.empty(len(m.loops),np.int32);m.loops.foreach_get('vertex_index',ix);h.update(ix.tobytes())
  for u in m.uv_layers:
   a=np.empty(len(u.data)*2,np.float32);u.data.foreach_get('uv',a);h.update(a.tobytes())
 for o in sorted(bpy.data.objects,key=lambda x:x.name):h.update(o.name.encode());h.update(np.array(o.matrix_basis,dtype=np.float64).tobytes())
 return h.hexdigest()
before=geom_hash()
for im in bpy.data.images:
 if not im.packed_file:continue
 raw=bytes(im.packed_file.data);h=hashlib.sha256(raw).hexdigest();p=T/(h+('.png' if raw[:8]==b'\x89PNG\r\n\x1a\n' else '.jpg'))
 if not p.exists():p.write_bytes(raw)
 im.filepath=str(p);im.unpack(method='REMOVE');im.filepath=str(p);imgs.append({'name':im.name,'path':str(p.relative_to(OUT)),'sha256':h,'bytes':len(raw),'size':list(im.size),'color_space':im.colorspace_settings.name})
assert geom_hash()==before
out=D/'Sunward_Authoring_Editable.blend';bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True);bpy.ops.file.make_paths_relative();bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
rep={'original_authoring_sha256':source_sha,'portable_path':str(out.relative_to(OUT)),'portable_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'portable_bytes':out.stat().st_size,'geometry_uv_object_transform_sha256_before_and_after':before,'mesh_datablocks':len(bpy.data.meshes),'object_count':len(bpy.data.objects),'external_images':imgs,'change_scope':'Delivery copy only: packed image bytes extracted unchanged, paths relative. Mesh/UV/object transforms unchanged. Original authoring file preserved.'}
(ROOT/'evidence/portable_authoring.json').write_text(json.dumps(rep,indent=2));print('PORTABLE_AUTHORING',rep['portable_bytes'],rep['portable_sha256'],flush=True)
