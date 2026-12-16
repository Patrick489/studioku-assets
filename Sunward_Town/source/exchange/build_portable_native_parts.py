import bpy,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'portable_exchange';N=OUT/'native_runtime';(N/'districts').mkdir(parents=True,exist_ok=True);T=OUT/'native_textures';T.mkdir(exist_ok=True)
M=json.load(open(ROOT/'manifest.json'));S=bpy.context.scene;images=[]
for im in bpy.data.images:
 if not im.packed_file:continue
 raw=bytes(im.packed_file.data);h=hashlib.sha256(raw).hexdigest();suffix='.png' if raw[:8]==b'\x89PNG\r\n\x1a\n' else '.jpg';p=T/(h+suffix)
 if not p.exists():p.write_bytes(raw)
 im.filepath=str(p);im.unpack(method='REMOVE');im.filepath=str(p);images.append({'name':im.name,'path':str(p.relative_to(OUT)),'sha256':h,'bytes':len(raw),'color_space':im.colorspace_settings.name,'size':list(im.size)})
# Local PBR graphs in each native library reference the same external image files.
# Avoid nested linked-material IDs, which Blender can rename across separately written libraries.
parts=[]
for e in M['entries']:
 c=bpy.data.collections[e['collection']];c.hide_viewport=False;c.hide_render=False;ps=bpy.data.scenes.new('EDIT_'+c.name);ps.unit_settings.system='METRIC';ps.unit_settings.scale_length=1.;ps.world=S.world;ps.collection.children.link(c);ps['source_full_runtime_sha256']=M['runtime_source_sha256'];ps['LOD_RULE']=M['lod_activation']
 p=N/'districts'/(c.name+'.blend');bpy.data.libraries.write(str(p),{ps},path_remap='RELATIVE_ALL',fake_user=False,compress=True);parts.append({'id':e['id'],'level':e['level'],'collection':e['collection'],'default':e['recommended_default'],'path':str(p.relative_to(OUT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()});bpy.data.scenes.remove(ps);print('PORTABLE_NATIVE_PART',e['id'],e['level'],p.stat().st_size,flush=True)
report={'full_runtime_sha256':M['runtime_source_sha256'],'parts':parts,'images':images,'material_strategy':'Local graphs in each partition library; exact shared external image paths','main':'native_runtime/Sunward_Town_Open_Me.blend','expected_default_meshes':sum(e['mesh_objects'] for e in M['entries'] if e['recommended_default']),'expected_default_triangles':sum(e['evaluated_triangles'] for e in M['entries'] if e['recommended_default'])}
(ROOT/'evidence/portable_native_parts.json').write_text(json.dumps(report,indent=2));print('PORTABLE_NATIVE_PARTS_COMPLETE',len(parts),max(x['bytes'] for x in parts),flush=True)
